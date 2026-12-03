import copy
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tests.turns import test_turnplaylimit
from portable_deck.core.game import Game
from portable_deck.core.turnplaylimit import effective_turn_play_limit
from portable_deck.core.actionavailability import drop_availability
from portable_deck.core.sessionstatus import build_session_status
from portable_deck.core.settingsvalidation import validate_settings
from portable_deck.core.rulesoverview import build_rules_overview, format_rules_overview
from portable_deck.app.configurationinfo import configuration_values
from portable_deck.app.sessionstorage import save_session, load_session
from portable_deck.app.settingspresets import save_preset, load_preset
from portable_deck.cli import main


class IndividualPlayLimitTests(unittest.TestCase):
    def game(self, **options):
        defaults=dict(enable_individual_play_limits=True,individual_play_limits=[0,None,3])
        defaults.update(options)
        g=test_turnplaylimit.TurnPlayLimitTests().game(**defaults)
        for p in g.players:p.hand[:]=['A','B','C','D']
        return g

    def test_zero_inheritance_larger_budget_and_undo_follow_current_player(self):
        g=self.game()
        self.assertEqual([p.turn_play_limit for p in build_session_status(g).players],[0,2,3])
        self.assertEqual(g.session.execute('play_card',card_index=0).code,'play_limit_exceeded')
        self.assertFalse(drop_availability(g,'hand',0).availability.allowed)
        self.assertTrue(g.session.execute('end_turn').success)
        self.assertTrue(g.session.execute('play_cards',card_indices=[0,1]).success)
        self.assertEqual(g.session.execute('play_card',card_index=0).code,'play_limit_exceeded')
        before=copy.deepcopy(g.capture_undo_state())
        self.assertTrue(g.session.execute('end_turn').success)
        self.assertEqual(build_session_status(g).turn_play_remaining,3)
        self.assertTrue(g.session.undo());self.assertEqual(g.capture_undo_state(),before)
        self.assertEqual(build_session_status(g).turn_play_remaining,0)
        self.assertTrue(g.session.execute('end_turn').success)
        self.assertTrue(g.session.execute('play_cards',card_indices=[0,1,2]).success)
        self.assertEqual(g.session.execute('play_card',card_index=0).code,'play_limit_exceeded')

    def test_personal_table_batch_and_drop_share_override_without_partial_play(self):
        g=self.game(individual_play_limits=[2,None,3],enable_personal_piles=True)
        self.assertTrue(g.session.execute('play_personal_pile',card_index=0,owner=0,pile_index=0).success)
        before=copy.deepcopy(g.capture_undo_state())
        self.assertEqual(g.session.execute('play_cards',card_indices=[0,1]).code,'play_limit_exceeded')
        self.assertEqual(g.capture_undo_state(),before)
        self.assertTrue(g.session.execute('play_card',card_index=0).success)
        self.assertFalse(drop_availability(g,'hand',0).availability.allowed)
        self.assertTrue(g.session.undo())
        self.assertTrue(drop_availability(g,'hand',0).availability.allowed)

    def test_switches_and_turn_end_modes_keep_correct_effective_limit(self):
        g=self.game(enable_individual_play_limits=False)
        self.assertEqual([effective_turn_play_limit(g,i) for i in range(3)],[2,2,2])
        g.enable_individual_play_limits=True;g.enable_turn_play_limit=False
        self.assertIsNone(effective_turn_play_limit(g))
        self.assertTrue(g.session.execute('play_cards',card_indices=[0,1,2]).success)
        for parameters in [dict(next_player=0),dict(next_player=2),dict(skip_next=True)]:
            g=self.game(individual_play_limits=[1,None,3])
            g.session.execute('play_card',card_index=0)
            self.assertTrue(g.session.execute('end_turn',**parameters).success)
            self.assertEqual(build_session_status(g).turn_play_remaining,effective_turn_play_limit(g))

    def test_validation_rejects_bad_types_counts_and_negative_values(self):
        for limits in [None,{},[0,None],[False,None,2],[0,-1,2],[0,'2',3],[0,1.5,3]]:
            with self.subTest(limits=limits):
                with self.assertRaises(ValueError):self.game(individual_play_limits=limits)
                with self.assertRaises(ValueError):validate_settings(dict(num_players=3,
                    enable_individual_play_limits=True,individual_play_limits=limits))
        for enabled in [1,'true',None]:
            with self.assertRaises(ValueError):self.game(enable_individual_play_limits=enabled)

    def test_save_legacy_restart_newdeal_presets_and_rules(self):
        g=self.game(allow_new_deal=True);g.session.execute('end_turn');g.session.execute('play_card',card_index=0)
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'save.json';save_session(g,path)
            loaded=load_session(Game,path)
            self.assertEqual(build_session_status(loaded).turn_play_remaining,1)
            self.assertTrue(loaded.session.undo());self.assertEqual(build_session_status(loaded).turn_play_remaining,2)
            self.assertEqual(loaded.restart().individual_play_limits,[0,None,3])
            self.assertTrue(loaded.session.execute('new_deal').success)
            self.assertEqual(loaded.individual_play_limits,[0,None,3])
            original=json.loads(path.read_text(encoding='utf-8'))
            data=copy.deepcopy(original);data.pop('enable_individual_play_limits');data.pop('individual_play_limits')
            path.write_text(json.dumps(data),encoding='utf-8')
            self.assertFalse(load_session(Game,path).enable_individual_play_limits)
            data=copy.deepcopy(original);data['individual_play_limits']=[0,-1,3]
            path.write_text(json.dumps(data),encoding='utf-8')
            with self.assertRaises(ValueError):load_session(Game,path)
            settings=dict(num_players=3,enable_turn_play_limit=True,turn_play_limit=2,
                          enable_individual_play_limits=True,individual_play_limits=[0,None,3])
            preset=Path(folder)/'preset.json'
            self.assertEqual(load_preset(preset,save_preset(preset,settings)).settings['individual_play_limits'],[0,None,3])
        self.assertEqual(configuration_values({'num_players':3,'individual_play_limits':[None]*3}),
                         configuration_values({'num_players':3}))
        self.assertIn('Individual play limits',format_rules_overview(build_rules_overview(g)))

    def test_cli_flags_headless_session_and_validation(self):
        args=['--players','3','--hand','3','--turn-play-limit','2','--player-play-limit','1','0',
              '--player-play-limit','3','3','--json']
        with patch('portable_deck.cli.run_cli',return_value=0) as run:main(args)
        self.assertEqual(run.call_args.args[0].individual_play_limits,[0,None,3])
        with patch('portable_deck.cli.run_cli',return_value=0) as run:
            main(['--players','2','--player-play-limit','1','0'])
        self.assertTrue(run.call_args.args[0].enable_turn_play_limit)
        self.assertEqual(effective_turn_play_limit(run.call_args.args[0],1),1)
        for extra in [['1','-1'],['4','2'],['1','2','--player-play-limit','1','3'],['0','2']]:
            with patch('sys.stderr',new_callable=io.StringIO):
                with self.assertRaises(SystemExit):main(['--players','3','--player-play-limit']+extra)
        script=f"import sys;from portable_deck.cli import main;main({args!r});assert 'tkinter' not in sys.modules"
        result=subprocess.run([sys.executable,'-B','-c',script],input='play 1\nend\nplay 1\nshow\nquit\n',
                              text=True,capture_output=True,timeout=30)
        self.assertEqual(result.returncode,0,result.stderr)
        lines=[json.loads(line) for line in result.stdout.splitlines()]
        self.assertTrue(any(line.get('code')=='play_limit_exceeded' for line in lines))
        status=next(line['view']['status'] for line in lines if line['type']=='view')
        self.assertEqual((status['turn_play_limit'],status['turn_play_remaining']),(2,1))
