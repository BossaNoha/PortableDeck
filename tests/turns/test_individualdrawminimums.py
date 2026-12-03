import copy
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tests.turns import test_turndrawminimum
from portable_deck.core.game import Game
from portable_deck.core.sessionstatus import build_session_status
from portable_deck.core.turndrawminimum import effective_turn_draw_minimum, draw_minimum_waived
from portable_deck.core.rulesoverview import build_rules_overview, format_rules_overview
from portable_deck.core.settingsvalidation import validate_settings
from portable_deck.app.configurationinfo import configuration_values
from portable_deck.app.turnhandoff import TurnHandoffController
from portable_deck.app.sessionstorage import save_session, load_session
from portable_deck.app.settingspresets import save_preset, load_preset
from portable_deck.cli import main


class IndividualDrawMinimumTests(unittest.TestCase):
    def game(self, **options):
        defaults = dict(enable_individual_draw_minimums=True, individual_draw_minimums=[0, None, 3])
        defaults.update(options)
        return test_turndrawminimum.TurnDrawMinimumTests().game(**defaults)

    def test_zero_inheritance_and_larger_minimum_follow_turn_and_undo(self):
        g = self.game()
        self.assertEqual([p.turn_draw_minimum for p in build_session_status(g).players], [0,2,3])
        self.assertTrue(g.session.execute('end_turn').success)
        self.assertEqual(g.session.execute('end_turn').code, 'draw_minimum_not_met')
        g.session.execute('draw_cards', count=2)
        before = copy.deepcopy(g.capture_undo_state())
        self.assertTrue(g.session.execute('end_turn').success)
        self.assertEqual(build_session_status(g).turn_draw_missing,3)
        self.assertTrue(g.session.undo());self.assertEqual(g.capture_undo_state(),before)
        self.assertEqual(build_session_status(g).turn_draw_missing,0)
        self.assertTrue(g.session.execute('end_turn').success)
        self.assertTrue(g.session.execute('draw_cards',count=2).success)
        result = g.session.execute('end_turn')
        self.assertEqual(result.code,'draw_minimum_not_met');self.assertIn('minimum 3',result.message)
        self.assertTrue(g.session.execute('draw_card').success)
        self.assertTrue(g.session.execute('end_turn').success)

    def test_each_turn_end_mode_uses_outgoing_player_and_failed_request_is_atomic(self):
        for parameters in [{}, dict(next_player=0), dict(next_player=2), dict(skip_next=True)]:
            g = self.game(individual_draw_minimums=[1,None,3])
            before = copy.deepcopy(g.capture_undo_state())
            self.assertEqual(g.session.execute('end_turn',**parameters).code,'draw_minimum_not_met')
            self.assertEqual(g.capture_undo_state(),before)
            self.assertTrue(g.session.execute('draw_card').success)
            self.assertTrue(g.session.execute('end_turn',**parameters).success)
            self.assertEqual(build_session_status(g).turn_draw_missing,
                             effective_turn_draw_minimum(g))

    def test_switches_and_waiver_use_effective_minimum(self):
        g = self.game(enable_individual_draw_minimums=False)
        self.assertEqual([effective_turn_draw_minimum(g,i) for i in range(3)],[2,2,2])
        g.enable_individual_draw_minimums=True;g.enable_turn_draw_minimum=False
        self.assertIsNone(effective_turn_draw_minimum(g))
        self.assertTrue(g.session.execute('end_turn').success)
        g.enable_turn_draw_minimum=True;g.waive_draw_minimum_when_empty=True;g.deck.flat_deck.clear()
        self.assertTrue(draw_minimum_waived(g));self.assertTrue(g.session.execute('end_turn').success)
        self.assertTrue(draw_minimum_waived(g));self.assertEqual(build_session_status(g).turn_draw_minimum,3)
        g.deck.flat_deck[:]=['SUPPLY'];self.assertFalse(draw_minimum_waived(g))
        self.assertEqual(g.session.execute('end_turn').code,'draw_minimum_not_met')

    def test_bounds_compare_each_players_effective_values_not_common_defaults(self):
        g = self.game(turn_draw_minimum=10,individual_draw_minimums=[0,1,2],
                      enable_individual_draw_limits=True,individual_draw_limits=[0,1,2])
        self.assertEqual([p.turn_draw_minimum for p in build_session_status(g).players],[0,1,2])
        for minimums in [[0,None,4],[1,None,3]]:
            with self.assertRaises(ValueError):
                self.game(individual_draw_minimums=minimums,enable_individual_draw_limits=True,
                          individual_draw_limits=[0,None,3])
        with self.assertRaises(ValueError): validate_settings(dict(num_players=3,
            enable_turn_draw_minimum=True,turn_draw_minimum=2,enable_individual_draw_minimums=True,
            individual_draw_minimums=[0,None,4],enable_turn_draw_limit=True,turn_draw_limit=3))

    def test_validation_rejects_bad_types_lengths_and_negative_minimums(self):
        for minimums in [None,{},[0,None],[True,None,2],[0,-1,2],[0,'2',3],[0,1.5,3]]:
            with self.subTest(minimums=minimums):
                with self.assertRaises(ValueError): self.game(individual_draw_minimums=minimums)
                with self.assertRaises(ValueError): validate_settings(dict(num_players=3,
                    enable_individual_draw_minimums=True,individual_draw_minimums=minimums))
        for enabled in [1,'true',None]:
            with self.assertRaises(ValueError): self.game(enable_individual_draw_minimums=enabled)

    def test_handoff_rechecks_requirement_and_undo_restores_usage(self):
        g = self.game(individual_draw_minimums=[1,None,3]);flow=TurnHandoffController(g.session,enabled=True)
        advance=lambda:g.session.execute('end_turn')
        self.assertEqual(flow.request(advance).code,'draw_minimum_not_met');self.assertFalse(flow.pending)
        g.session.execute('draw_card');self.assertTrue(flow.request(advance).success)
        self.assertTrue(g.session.undo());self.assertEqual(flow.confirm().code,'draw_minimum_not_met')
        self.assertEqual(g.current_player_index,0)

    def test_save_legacy_presets_restart_and_newdeal(self):
        g = self.game(allow_new_deal=True);g.session.execute('end_turn');g.session.execute('draw_card')
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'save.json';save_session(g,path)
            loaded=load_session(Game,path)
            self.assertEqual(build_session_status(loaded).turn_draw_missing,1)
            self.assertEqual(loaded.restart().individual_draw_minimums,[0,None,3])
            self.assertTrue(loaded.session.execute('new_deal').success)
            self.assertEqual(loaded.individual_draw_minimums,[0,None,3])
            self.assertTrue(loaded.session.undo());self.assertEqual(build_session_status(loaded).turn_draw_missing,1)
            data=json.loads(path.read_text(encoding='utf-8'))
            data.pop('enable_individual_draw_minimums');data.pop('individual_draw_minimums')
            path.write_text(json.dumps(data),encoding='utf-8')
            self.assertFalse(load_session(Game,path).enable_individual_draw_minimums)
            data['enable_individual_draw_minimums']=True;data['individual_draw_minimums']=[0,-1,3]
            path.write_text(json.dumps(data),encoding='utf-8')
            with self.assertRaises(ValueError):load_session(Game,path)
            settings=dict(num_players=3,enable_turn_draw_minimum=True,turn_draw_minimum=2,
                          enable_individual_draw_minimums=True,individual_draw_minimums=[0,None,3])
            preset=Path(folder)/'preset.json'
            self.assertEqual(load_preset(preset,save_preset(preset,settings)).settings['individual_draw_minimums'],[0,None,3])
        self.assertEqual(configuration_values({'num_players':3,'individual_draw_minimums':[None]*3}),
                         configuration_values({'num_players':3}))
        rules=format_rules_overview(build_rules_overview(g))
        self.assertIn('Individual draw minimums',rules);self.assertNotIn('SECRET',rules)

    def test_cli_flags_headless_session_and_validation(self):
        args=['--players','3','--hand','0','--turn-draw-minimum','2','--player-draw-minimum','1','0',
              '--player-draw-minimum','3','3','--json']
        with patch('portable_deck.cli.run_cli',return_value=0) as run:main(args)
        self.assertEqual(run.call_args.args[0].individual_draw_minimums,[0,None,3])
        with patch('portable_deck.cli.run_cli',return_value=0) as run:
            main(['--players','2','--player-draw-minimum','1','0'])
        self.assertTrue(run.call_args.args[0].enable_turn_draw_minimum)
        self.assertEqual(effective_turn_draw_minimum(run.call_args.args[0],1),1)
        for extra in [['1','-1'],['4','2'],['1','2','--player-draw-minimum','1','3'],['0','2']]:
            with patch('sys.stderr',new_callable=io.StringIO):
                with self.assertRaises(SystemExit):main(['--players','3','--player-draw-minimum']+extra)
        script=f"import sys;from portable_deck.cli import main;main({args!r});assert 'tkinter' not in sys.modules"
        result=subprocess.run([sys.executable,'-B','-c',script],input='end\nend\ndraw\nshow\nquit\n',
                              text=True,capture_output=True,timeout=30)
        self.assertEqual(result.returncode,0,result.stderr)
        lines=[json.loads(line) for line in result.stdout.splitlines()]
        self.assertTrue(any(line.get('code')=='draw_minimum_not_met' for line in lines))
        status=next(line['view']['status'] for line in lines if line['type']=='view')
        self.assertEqual((status['turn_draw_minimum'],status['turn_draw_missing']),(2,1))
