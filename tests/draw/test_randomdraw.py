import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, call

from tests.turns import test_turndrawlimit
from tests.turns.test_turnhandoff import HandoffGUI
from portable_deck.core.game import Game
from portable_deck.core.actionerrors import ActionValidationError
from portable_deck.core.sessionstatus import build_session_status
from portable_deck.core.settingsvalidation import validate_settings
from portable_deck.core.rulesoverview import build_rules_overview, format_rules_overview
from portable_deck.app.sessionstorage import save_session, load_session
from portable_deck.app.settingspresets import save_preset, load_preset
from portable_deck.cli import main

RANDOM='portable_deck.core.drawvariants.random.randrange'


class RandomDrawTests(unittest.TestCase):
    def game(self, **options):
        defaults=dict(allow_draw_random_cards=True,allow_draw_multiple_cards=False)
        defaults.update(options)
        return test_turndrawlimit.TurnDrawLimitTests().game(**defaults)

    def test_uniform_index_ranges_without_replacement_preserve_remaining_order_and_undo(self):
        g=self.game();before=copy.deepcopy(g.capture_undo_state())
        with patch(RANDOM,side_effect=[2,0,9]) as pick:
            result=g.session.execute('draw_random_cards',count=3)
        self.assertTrue(result.success);self.assertEqual(result.value,('SECRET_2','SECRET_0','SECRET_11'))
        self.assertEqual(pick.call_args_list,[call(12),call(11),call(10)])
        self.assertEqual(g.deck.flat_deck,['SECRET_1']+[f'SECRET_{i}' for i in range(3,11)])
        self.assertEqual(g.cards_drawn_this_turn,3)
        self.assertNotIn('SECRET',repr(result.events)+repr(result.messages))
        self.assertEqual(len(g.undo_stack),1);g.session.checkpoint_callback.assert_called_once()
        self.assertTrue(g.session.undo());self.assertEqual(g.capture_undo_state(),before)
        g=self.game();g.deck.flat_deck[:]=['DUPLICATE','DUPLICATE','OTHER']
        with patch(RANDOM,return_value=0):self.assertTrue(g.session.execute('draw_random_cards',count=2).success)
        self.assertEqual(g.players[0].hand,['DUPLICATE','DUPLICATE']);self.assertEqual(g.deck.flat_deck,['OTHER'])

    def test_whole_batch_checks_budget_capacity_and_invalid_counts_before_randomness(self):
        for options,count,code in [(dict(turn_draw_limit=1),2,'draw_limit_exceeded'),
                                    (dict(enable_turn_draw_limit=False),13,'insufficient_cards')]:
            g=self.game(**options);before=copy.deepcopy(g.capture_undo_state())
            with patch(RANDOM) as pick:
                self.assertEqual(g.session.execute('draw_random_cards',count=count).code,code)
                with self.assertRaises(ActionValidationError):g.draw_random_cards(count)
                pick.assert_not_called()
            self.assertEqual(g.capture_undo_state(),before)
        g=self.game();before=copy.deepcopy(g.capture_undo_state())
        for count in [0,-1,True,'2',2.5,None]:
            self.assertEqual(g.session.execute('draw_random_cards',count=count).code,'invalid_count')
        self.assertEqual(g.capture_undo_state(),before)

    def test_named_source_access_empty_source_and_switches(self):
        g=self.game();g.draw_piles.add('mine','Mine',['A','B','C'],owner=0)
        g.draw_piles.add('other','Other',['X'],owner=1)
        self.assertEqual(g.session.execute('draw_random_cards',draw_pile_id='other').code,'access_denied')
        with patch(RANDOM,return_value=1):
            self.assertTrue(g.session.execute('draw_random_cards',draw_pile_id='mine').success)
        self.assertEqual(g.players[0].hand,['B']);self.assertEqual(g.draw_piles.get('mine').cards,['A','C'])
        self.assertEqual(len(g.deck.flat_deck),12)
        g=self.game();g.deck.flat_deck.clear()
        self.assertEqual(g.session.execute('draw_random_cards').code,'empty_deck')
        for options in [dict(allow_draw_random_cards=False),dict(enable_special_actions=False)]:
            self.assertEqual(self.game(**options).session.execute('draw_random_cards').code,'action_disabled')

    def test_refill_retains_discard_top_and_undo_restores_both_sources(self):
        g=self.game(enable_linked_recycling=True,allow_recycle_discard_to_deck=True,
                    draw_pile_recycling={'main':dict(personal=False,pile_index=0,automatic=True,keep_top=True)})
        g.deck.flat_deck[:]=['OLD'];g.discard_pile[:]=['RECYCLE_A','RECYCLE_B','RETAIN']
        before=copy.deepcopy(g.capture_undo_state())
        with patch(RANDOM,side_effect=[0,1,0]),patch('portable_deck.core.gametable.random.shuffle',side_effect=lambda cards:None):
            self.assertTrue(g.session.execute('draw_random_cards',count=3).success)
        self.assertEqual(g.players[0].hand,['OLD','RECYCLE_B','RECYCLE_A'])
        self.assertEqual(g.discard_pile,['RETAIN'])
        self.assertTrue(g.session.undo());self.assertEqual(g.capture_undo_state(),before)

    def test_shared_turn_budget_minimum_phase_and_failed_event_rollback(self):
        g=self.game(enable_turn_draw_minimum=True,turn_draw_minimum=2,require_draw_minimum_before_play=True,
                    block_draw_after_play=True,enable_individual_draw_limits=True,individual_draw_limits=[2,None,None])
        self.assertTrue(g.session.execute('draw_card').success)
        with patch(RANDOM,return_value=0):self.assertTrue(g.session.execute('draw_random_cards').success)
        self.assertEqual(build_session_status(g).turn_draw_missing,0)
        self.assertEqual(g.session.execute('draw_random_cards').code,'draw_limit_exceeded')
        self.assertTrue(g.session.execute('play_card',card_index=0).success)
        self.assertEqual(g.session.execute('draw_random_cards').code,'draw_after_play_blocked')
        g=self.game();before=copy.deepcopy(g.capture_undo_state());original=g.log_action;calls=[]
        def fail(*args,**kwargs):
            calls.append(1)
            if len(calls)==2:raise ValueError('event failed')
            return original(*args,**kwargs)
        with patch.object(g,'log_action',side_effect=fail):
            self.assertFalse(g.session.execute('draw_random_cards',count=3).success)
        self.assertEqual(g.capture_undo_state(),before);self.assertFalse(g.undo_stack)

    def test_gui_prompt_caps_count_and_cancel(self):
        g=self.game(turn_draw_limit=2);gui=HandoffGUI(g,enabled=False)
        with patch('tkinter.simpledialog.askinteger',return_value=2) as question,patch(RANDOM,return_value=0):
            self.assertTrue(gui.draw_random_cards().success)
        self.assertEqual(question.call_args.args[0],'Draw random cards')
        self.assertEqual(question.call_args.kwargs['maxvalue'],2)
        g=self.game();gui=HandoffGUI(g,enabled=False);before=copy.deepcopy(g.capture_undo_state())
        with patch('tkinter.simpledialog.askinteger',return_value=None):self.assertIsNone(gui.draw_random_cards())
        self.assertEqual(g.capture_undo_state(),before)

    def test_save_legacy_restart_newdeal_presets_and_validation(self):
        g=self.game(allow_new_deal=True)
        with patch(RANDOM,return_value=0):g.session.execute('draw_random_cards',count=2)
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'save.json';save_session(g,path)
            loaded=load_session(Game,path);self.assertTrue(loaded.allow_draw_random_cards)
            self.assertEqual(build_session_status(loaded).turn_draw_remaining,1)
            self.assertTrue(loaded.session.undo());self.assertFalse(loaded.players[0].hand)
            self.assertTrue(loaded.restart().allow_draw_random_cards)
            self.assertTrue(loaded.session.execute('new_deal').success);self.assertTrue(loaded.allow_draw_random_cards)
            original=json.loads(path.read_text(encoding='utf-8'))
            data=copy.deepcopy(original);data.pop('allow_draw_random_cards')
            path.write_text(json.dumps(data),encoding='utf-8')
            self.assertFalse(load_session(Game,path).allow_draw_random_cards)
            for value in [1,'true',None]:
                with self.assertRaises(ValueError):self.game(allow_draw_random_cards=value)
                with self.assertRaises(ValueError):validate_settings({'allow_draw_random_cards':value})
                data=copy.deepcopy(original);data['allow_draw_random_cards']=value
                path.write_text(json.dumps(data),encoding='utf-8')
                with self.assertRaises(ValueError):load_session(Game,path)
            preset=Path(folder)/'preset.json';settings=dict(num_players=3,enable_special_actions=True,allow_draw_random_cards=True)
            self.assertTrue(load_preset(preset,save_preset(preset,settings)).settings['allow_draw_random_cards'])
        self.assertIn('Draw random cards without shuffling',format_rules_overview(build_rules_overview(g)))

    def test_cli_headless_flag_and_private_output(self):
        g=self.game();g.deck.flat_deck[:]=['UNIQUE_PRIVATE_A','UNIQUE_PRIVATE_B']
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'save.json';save_session(g,path);args=['--load',str(path),'--json']
            script=f"import sys;from portable_deck.cli import main;main({args!r});assert 'tkinter' not in sys.modules"
            result=subprocess.run([sys.executable,'-B','-c',script],input='draw-random 1\nquit\n',
                                  text=True,capture_output=True,timeout=30)
        self.assertEqual(result.returncode,0,result.stderr);self.assertNotIn('UNIQUE_PRIVATE',result.stdout)
        lines=[json.loads(line) for line in result.stdout.splitlines()]
        self.assertTrue(any(line.get('action')=='draw_random_cards' and line['success'] for line in lines))
        with patch('portable_deck.cli.run_cli',return_value=0) as run:main(['--draw-random-cards','--hand','0'])
        self.assertTrue(run.call_args.args[0].allow_draw_random_cards)
