import copy
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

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


class DrawToHandSizeTests(unittest.TestCase):
    def game(self, **options):
        defaults=dict(allow_draw_to_hand_size=True,allow_draw_multiple_cards=False)
        defaults.update(options)
        return test_turndrawlimit.TurnDrawLimitTests().game(**defaults)

    def test_draws_only_difference_independently_of_multi_draw_setting_one_undo(self):
        g=self.game();g.players[0].hand[:]=['OLD_A','OLD_B']
        before=copy.deepcopy(g.capture_undo_state())
        result=g.session.execute('draw_to_hand_size',target_size=5)
        self.assertTrue(result.success);self.assertEqual(len(result.value),3)
        self.assertEqual(len(g.players[0].hand),5)
        self.assertEqual(g.players[0].hand[:2],['OLD_A','OLD_B'])
        self.assertEqual(g.cards_drawn_this_turn,3);self.assertEqual(len(g.undo_stack),1)
        g.session.checkpoint_callback.assert_called_once()
        self.assertNotIn('SECRET',repr(result.events)+repr(result.messages))
        self.assertTrue(g.session.undo());self.assertEqual(g.capture_undo_state(),before)

    def test_target_reached_and_invalid_targets_do_not_change_state(self):
        g=self.game();g.players[0].hand[:]=['A','B']
        before=copy.deepcopy(g.capture_undo_state())
        for target in [0,1,2]:
            self.assertEqual(g.session.execute('draw_to_hand_size',target_size=target).code,'hand_target_reached')
            self.assertEqual(g.capture_undo_state(),before)
        for target in [-1,True,'3',3.5,None]:
            self.assertEqual(g.session.execute('draw_to_hand_size',target_size=target).code,'invalid_count')
            self.assertEqual(g.capture_undo_state(),before)
        self.assertFalse(g.undo_stack);g.session.checkpoint_callback.assert_not_called()

    def test_entire_delta_is_checked_before_first_draw(self):
        for options,target,code in [(dict(turn_draw_limit=2),3,'draw_limit_exceeded'),
                                    (dict(enable_turn_draw_limit=False),13,'insufficient_cards')]:
            g=self.game(**options);before=copy.deepcopy(g.capture_undo_state())
            with patch.object(g,'deal_card_to_current',wraps=g.deal_card_to_current) as draw:
                self.assertEqual(g.session.execute('draw_to_hand_size',target_size=target).code,code)
                with self.assertRaises(ActionValidationError):g.draw_to_hand_size(target)
                draw.assert_not_called()
            self.assertEqual(g.capture_undo_state(),before)

    def test_named_piles_access_and_automatic_recycling(self):
        g=self.game();g.draw_piles.add('own','Own',['A','B'],owner=0)
        g.draw_piles.add('other','Other',['X'],owner=1)
        self.assertEqual(g.session.execute('draw_to_hand_size',target_size=1,draw_pile_id='other').code,'access_denied')
        self.assertTrue(g.session.execute('draw_to_hand_size',target_size=2,draw_pile_id='own').success)
        self.assertEqual(len(g.deck.flat_deck),12)
        g=self.game(enable_linked_recycling=True,allow_recycle_discard_to_deck=True,
                    draw_pile_recycling={'main':dict(personal=False,pile_index=0,automatic=True,keep_top=True)})
        g.deck.flat_deck[:]=['DRAW'];g.discard_pile[:]=['RECYCLE','TOP']
        before=copy.deepcopy(g.capture_undo_state())
        self.assertTrue(g.session.execute('draw_to_hand_size',target_size=2).success)
        self.assertEqual(g.discard_pile,['TOP'])
        self.assertTrue(g.session.undo());self.assertEqual(g.capture_undo_state(),before)

    def test_flags_individual_budget_minimum_and_failure_rollback(self):
        for options in [dict(allow_draw_to_hand_size=False),dict(enable_special_actions=False)]:
            g=self.game(**options)
            self.assertEqual(g.session.execute('draw_to_hand_size',target_size=1).code,'action_disabled')
        g=self.game(enable_individual_draw_limits=True,individual_draw_limits=[1,None,None],
                    enable_turn_draw_minimum=True,turn_draw_minimum=1)
        self.assertEqual(g.session.execute('draw_to_hand_size',target_size=2).code,'draw_limit_exceeded')
        self.assertTrue(g.session.execute('draw_to_hand_size',target_size=1).success)
        self.assertEqual(build_session_status(g).turn_draw_missing,0)
        self.assertTrue(g.session.end_turn_availability().allowed)
        g=self.game();before=copy.deepcopy(g.capture_undo_state())
        with patch.object(g,'log_action',side_effect=ValueError('event failed')):
            self.assertFalse(g.session.execute('draw_to_hand_size',target_size=2).success)
        self.assertEqual(g.capture_undo_state(),before)

    def test_gui_prompt_target_bounds_cancel_and_stale_hand(self):
        g=self.game();g.players[0].hand[:]=['A','B'];gui=HandoffGUI(g,enabled=False)
        with patch('tkinter.simpledialog.askinteger',return_value=4) as question:
            self.assertTrue(gui.draw_to_hand_size().success)
        self.assertEqual(question.call_args.kwargs['minvalue'],3)
        self.assertEqual(question.call_args.kwargs['maxvalue'],5)
        before=copy.deepcopy(g.capture_undo_state())
        with patch('tkinter.simpledialog.askinteger',return_value=None):
            self.assertIsNone(gui.draw_to_hand_size())
        self.assertEqual(g.capture_undo_state(),before)
        def change(*a,**kw):g.players[0].hand.append('CHANGED');return 5
        with patch('tkinter.simpledialog.askinteger',side_effect=change),patch(
            'portable_deck.ui.gameguiactions.messagebox.showwarning') as warning:
            self.assertIsNone(gui.draw_to_hand_size());warning.assert_called_once()
        self.assertEqual(g.cards_drawn_this_turn,2)

    def test_save_legacy_presets_restart_and_validation(self):
        g=self.game(allow_new_deal=True);g.session.execute('draw_to_hand_size',target_size=2)
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'save.json';save_session(g,path)
            loaded=load_session(Game,path)
            self.assertTrue(loaded.allow_draw_to_hand_size)
            self.assertEqual(build_session_status(loaded).turn_draw_remaining,1)
            self.assertTrue(loaded.session.undo());self.assertFalse(loaded.players[0].hand)
            self.assertTrue(loaded.restart().allow_draw_to_hand_size)
            self.assertTrue(loaded.session.execute('new_deal').success)
            self.assertTrue(loaded.allow_draw_to_hand_size)
            original=json.loads(path.read_text(encoding='utf-8'))
            data=copy.deepcopy(original);data.pop('allow_draw_to_hand_size')
            path.write_text(json.dumps(data),encoding='utf-8')
            self.assertFalse(load_session(Game,path).allow_draw_to_hand_size)
            for value in [1,'true',None]:
                with self.assertRaises(ValueError):self.game(allow_draw_to_hand_size=value)
                with self.assertRaises(ValueError):validate_settings({'allow_draw_to_hand_size':value})
                data=copy.deepcopy(original);data['allow_draw_to_hand_size']=value
                path.write_text(json.dumps(data),encoding='utf-8')
                with self.assertRaises(ValueError):load_session(Game,path)
            settings=dict(num_players=3,enable_special_actions=True,allow_draw_to_hand_size=True)
            preset=Path(folder)/'preset.json'
            self.assertTrue(load_preset(preset,save_preset(preset,settings)).settings['allow_draw_to_hand_size'])
        self.assertIn('Draw to a chosen hand size',format_rules_overview(build_rules_overview(g)))

    def test_cli_headless_flag_and_command(self):
        args=['--players','2','--hand','0','--draw-to-hand-size','--turn-draw-limit','3','--json']
        with patch('portable_deck.cli.run_cli',return_value=0) as run:main(args)
        self.assertTrue(run.call_args.args[0].allow_draw_to_hand_size)
        self.assertTrue(run.call_args.args[0].enable_special_actions)
        script=f"import sys;from portable_deck.cli import main;main({args!r});assert 'tkinter' not in sys.modules"
        result=subprocess.run([sys.executable,'-B','-c',script],input='draw-to 2\ndraw-to 2\ndraw-to 4\nshow\nquit\n',
                              text=True,capture_output=True,timeout=30)
        self.assertEqual(result.returncode,0,result.stderr)
        lines=[json.loads(line) for line in result.stdout.splitlines()]
        self.assertTrue(any(line.get('code')=='hand_target_reached' for line in lines))
        self.assertTrue(any(line.get('code')=='draw_limit_exceeded' for line in lines))
        status=next(line['view']['status'] for line in lines if line['type']=='view')
        self.assertEqual(status['cards_drawn_this_turn'],2)
        self.assertNotIn('SECRET',result.stdout)
