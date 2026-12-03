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
from portable_deck.core.dealtohandsize import deal_to_hand_size, deal_target_bounds
from portable_deck.core.actionerrors import ActionValidationError
from portable_deck.core.actionavailability import action_availability
from portable_deck.core.settingsvalidation import validate_settings
from portable_deck.core.rulesoverview import build_rules_overview, format_rules_overview
from portable_deck.app.sessionstorage import save_session, load_session
from portable_deck.app.settingspresets import save_preset, load_preset
from portable_deck.cli import main


class DealToHandSizeTests(unittest.TestCase):
    def game(self, **options):
        defaults=dict(allow_deal_to_hand_size=True,allow_deal_cards=False)
        defaults.update(options)
        g=test_turndrawlimit.TurnDrawLimitTests().game(**defaults)
        g.players[0].hand[:]=['OLD0'];g.players[1].hand[:]=['OLD1','OLD2','OLD3']
        return g

    def test_unequal_hands_round_robin_skip_satisfied_one_undo_checkpoint(self):
        g=self.game();before=copy.deepcopy(g.capture_undo_state())
        result=g.session.execute('deal_to_hand_size',target_size=3)
        self.assertTrue(result.success);self.assertEqual(result.value,5)
        self.assertEqual(g.players[0].hand,['OLD0','SECRET_0','SECRET_2'])
        self.assertEqual(g.players[1].hand,['OLD1','OLD2','OLD3'])
        self.assertEqual(g.players[2].hand,['SECRET_1','SECRET_3','SECRET_4'])
        self.assertEqual(len(g.undo_stack),1);g.session.checkpoint_callback.assert_called_once()
        self.assertNotIn('SECRET',repr(result.events)+repr(result.messages))
        self.assertEqual(g.cards_drawn_this_turn,0)
        self.assertTrue(g.session.undo());self.assertEqual(g.capture_undo_state(),before)

    def test_reverse_direction_and_departed_players(self):
        g=self.game();g.turn_direction=-1;g.players[1].hand=[]
        self.assertTrue(g.session.execute('deal_to_hand_size',target_size=2).success)
        self.assertEqual(g.players[0].hand,['OLD0','SECRET_0'])
        self.assertEqual(g.players[2].hand,['SECRET_1','SECRET_3'])
        self.assertEqual(g.players[1].hand,['SECRET_2','SECRET_4'])
        g=self.game();g.left_players=[2]
        self.assertTrue(g.session.execute('deal_to_hand_size',target_size=2).success)
        self.assertEqual(g.players[2].hand,[])
        self.assertEqual([len(p.hand) for p in g.players],[2,3,0])

    def test_full_capacity_check_direct_and_session_and_feasible_bounds(self):
        g=self.game();g.deck.flat_deck[:]=['A','B','C','D']
        before=copy.deepcopy(g.capture_undo_state())
        self.assertEqual(deal_target_bounds(g),(1,2))
        with patch.object(g.deck,'draw_card',wraps=g.deck.draw_card) as draw:
            self.assertEqual(g.session.execute('deal_to_hand_size',target_size=3).code,'insufficient_cards')
            with self.assertRaises(ActionValidationError):deal_to_hand_size(g,3)
            draw.assert_not_called()
        self.assertEqual(g.capture_undo_state(),before)
        g=self.game();g.players[0].hand=[];g.deck.flat_deck[:]=['ONE']
        self.assertFalse(action_availability(g,'deal_to_hand_size').allowed)
        self.assertEqual(deal_target_bounds(g),(1,0))

    def test_independent_distribution_does_not_spend_or_fulfill_draw_requirements(self):
        g=self.game(turn_draw_limit=0,block_draw_after_play=True)
        self.assertTrue(g.session.execute('play_card',card_index=0).success)
        self.assertTrue(g.session.execute('deal_to_hand_size',target_size=2).success)
        self.assertEqual(g.cards_drawn_this_turn,0)
        g=self.game(enable_turn_draw_minimum=True,turn_draw_minimum=2)
        self.assertTrue(g.session.execute('deal_to_hand_size',target_size=2).success)
        self.assertEqual(g.session.execute('end_turn').code,'draw_minimum_not_met')

    def test_named_source_access_no_automatic_refill_and_flags(self):
        g=self.game();g.draw_piles.add('reserve','Reserve',['A','B','C'])
        g.draw_piles.add('other','Other',['X'],owner=1)
        self.assertEqual(g.session.execute('deal_to_hand_size',target_size=2,draw_pile_id='other').code,'access_denied')
        self.assertTrue(g.session.execute('deal_to_hand_size',target_size=2,draw_pile_id='reserve').success)
        self.assertEqual(len(g.deck.flat_deck),12)
        for options in [dict(allow_deal_to_hand_size=False),dict(enable_special_actions=False)]:
            self.assertEqual(self.game(**options).session.execute('deal_to_hand_size',target_size=2).code,'action_disabled')
        g=self.game(enable_linked_recycling=True,allow_recycle_discard_to_deck=True,
                    draw_pile_recycling={'main':dict(personal=False,pile_index=0,automatic=True)})
        g.deck.flat_deck[:]=['ONE'];g.discard_pile[:]=['RECYCLE']*10
        before=copy.deepcopy(g.capture_undo_state())
        self.assertEqual(g.session.execute('deal_to_hand_size',target_size=2).code,'insufficient_cards')
        self.assertEqual(g.capture_undo_state(),before)

    def test_invalid_targets_satisfied_hands_and_failed_logging_rollback(self):
        g=self.game();before=copy.deepcopy(g.capture_undo_state())
        for value in [-1,True,'2',2.5,None]:
            self.assertEqual(g.session.execute('deal_to_hand_size',target_size=value).code,'invalid_count')
            self.assertEqual(g.capture_undo_state(),before)
        self.assertEqual(g.session.execute('deal_to_hand_size',target_size=0).code,'hand_target_reached')
        with patch.object(g,'log_action',side_effect=ValueError('event failed')):
            self.assertFalse(g.session.execute('deal_to_hand_size',target_size=2).success)
        self.assertEqual(g.capture_undo_state(),before)

    def test_gui_prompt_bounds_cancellation_and_changed_player_count(self):
        g=self.game();gui=HandoffGUI(g,enabled=False)
        with patch('tkinter.simpledialog.askinteger',return_value=3) as question:
            self.assertTrue(gui.deal_to_hand_size().success)
        self.assertEqual(question.call_args.kwargs['minvalue'],1)
        self.assertEqual(question.call_args.kwargs['maxvalue'],5)
        before=copy.deepcopy(g.capture_undo_state())
        with patch('tkinter.simpledialog.askinteger',return_value=None):self.assertIsNone(gui.deal_to_hand_size())
        self.assertEqual(g.capture_undo_state(),before)
        def change(*a,**kw):g.players[2].hand.append('CHANGED');return 4
        with patch('tkinter.simpledialog.askinteger',side_effect=change),patch(
            'portable_deck.ui.gameguiactions.messagebox.showwarning') as warning:
            self.assertIsNone(gui.deal_to_hand_size());warning.assert_called_once()
        self.assertEqual(len(g.players[0].hand),3)

    def test_save_legacy_restart_presets_newdeal_and_validation(self):
        g=self.game(allow_new_deal=True);g.session.execute('deal_to_hand_size',target_size=2)
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'save.json';save_session(g,path)
            loaded=load_session(Game,path);self.assertTrue(loaded.allow_deal_to_hand_size)
            self.assertTrue(loaded.session.undo());self.assertEqual(len(loaded.players[0].hand),1)
            self.assertTrue(loaded.restart().allow_deal_to_hand_size)
            self.assertTrue(loaded.session.execute('new_deal').success);self.assertTrue(loaded.allow_deal_to_hand_size)
            original=json.loads(path.read_text(encoding='utf-8'))
            data=copy.deepcopy(original);data.pop('allow_deal_to_hand_size')
            path.write_text(json.dumps(data),encoding='utf-8')
            self.assertFalse(load_session(Game,path).allow_deal_to_hand_size)
            for value in [1,'true',None]:
                with self.assertRaises(ValueError):self.game(allow_deal_to_hand_size=value)
                with self.assertRaises(ValueError):validate_settings({'allow_deal_to_hand_size':value})
                data=copy.deepcopy(original);data['allow_deal_to_hand_size']=value
                path.write_text(json.dumps(data),encoding='utf-8')
                with self.assertRaises(ValueError):load_session(Game,path)
            preset=Path(folder)/'preset.json';settings=dict(num_players=3,enable_special_actions=True,allow_deal_to_hand_size=True)
            self.assertTrue(load_preset(preset,save_preset(preset,settings)).settings['allow_deal_to_hand_size'])
        self.assertIn('Deal active hands up to a chosen size',format_rules_overview(build_rules_overview(g)))

    def test_cli_headless_flag_and_command(self):
        args=['--players','3','--hand','0','--deal-to-hand-size','--json']
        with patch('portable_deck.cli.run_cli',return_value=0) as run:main(args)
        self.assertTrue(run.call_args.args[0].allow_deal_to_hand_size)
        script=f"import sys;from portable_deck.cli import main;main({args!r});assert 'tkinter' not in sys.modules"
        result=subprocess.run([sys.executable,'-B','-c',script],input='deal-to 2\ndeal-to 2\nshow\nquit\n',
                              text=True,capture_output=True,timeout=30)
        self.assertEqual(result.returncode,0,result.stderr)
        lines=[json.loads(line) for line in result.stdout.splitlines()]
        self.assertTrue(any(line.get('code')=='hand_target_reached' for line in lines))
        status=next(line['view']['status'] for line in lines if line['type']=='view')
        self.assertEqual([p['card_count'] for p in status['players']],[2,2,2])
        self.assertEqual(status['cards_drawn_this_turn'],0)
