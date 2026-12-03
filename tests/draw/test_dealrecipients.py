import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from tests.draw import test_dealtohandsize
from tests.turns.test_turnhandoff import HandoffGUI
from portable_deck.core.game import Game
from portable_deck.core.actionerrors import ActionValidationError
from portable_deck.core.actionavailability import action_availability
from portable_deck.core.selectionsnapshot import build_selection_snapshot
from portable_deck.core.sessionstatus import build_session_status
from portable_deck.core.settingsvalidation import validate_settings
from portable_deck.core.rulesoverview import build_rules_overview, format_rules_overview
from portable_deck.ui.dealrecipientsui import DealRecipientsUI
from portable_deck.app.sessionstorage import save_session, load_session
from portable_deck.app.settingspresets import save_preset, load_preset
from portable_deck.cli import main


class DealRecipientTests(unittest.TestCase):
    def game(self, **options):
        defaults=dict(allow_deal_cards=True,allow_choose_deal_recipients=True)
        defaults.update(options)
        return test_dealtohandsize.DealToHandSizeTests().game(**defaults)

    def test_selected_only_round_robin_order_and_one_undo(self):
        g=self.game();before=copy.deepcopy(g.capture_undo_state())
        result=g.session.execute('deal_cards',count=2,recipients=[2,0])
        self.assertTrue(result.success);self.assertEqual(result.value,4)
        self.assertEqual(g.players[0].hand,['OLD0','SECRET_0','SECRET_2'])
        self.assertEqual(g.players[1].hand,before['players'][1]['hand'])
        self.assertEqual(g.players[2].hand,['SECRET_1','SECRET_3'])
        self.assertEqual(result.events[-1]['recipients'],('Player1','Player3'))
        self.assertNotIn('SECRET',repr(result.events)+repr(result.messages))
        self.assertEqual(len(g.undo_stack),1);g.session.checkpoint_callback.assert_called_once()
        self.assertTrue(g.session.undo());self.assertEqual(g.capture_undo_state(),before)

    def test_reverse_actor_omitted_and_partial_source_capacity(self):
        g=self.game();g.turn_direction=-1;g.deck.flat_deck[:]=['A','B','C','D']
        self.assertTrue(g.session.execute('deal_cards',count=2,recipients=[1,2]).success)
        self.assertEqual(g.players[2].hand,['A','C'])
        self.assertEqual(g.players[1].hand[-2:],['B','D'])
        self.assertEqual(g.players[0].hand,['OLD0'])
        g=self.game();g.deck.flat_deck[:]=['ONE']
        self.assertTrue(action_availability(g,'deal_cards').allowed)
        self.assertTrue(g.session.execute('deal_cards',count=1,recipients=[2]).success)
        self.assertEqual(g.players[2].hand,['ONE'])

    def test_invalid_empty_duplicate_departed_and_oversized_refuse_atomically(self):
        g=self.game();g.left_players=[2];before=copy.deepcopy(g.capture_undo_state())
        for recipients in [[],[0,0],[2],[3],[-1],[True],['1'],{},'1']:
            with self.subTest(recipients=recipients):
                self.assertEqual(g.session.execute('deal_cards',count=1,recipients=recipients).code,'invalid_target')
                self.assertEqual(g.capture_undo_state(),before)
        with patch.object(g.deck,'draw_card',wraps=g.deck.draw_card) as draw:
            self.assertEqual(g.session.execute('deal_cards',count=7,recipients=[0,1]).code,'insufficient_cards')
            with self.assertRaises(ActionValidationError):g.deal_cards(7,recipients=[0,1])
            draw.assert_not_called()
        self.assertEqual(g.capture_undo_state(),before);self.assertFalse(g.undo_stack)

    def test_switch_legacy_all_active_and_distribution_does_not_count_as_draws(self):
        g=self.game(allow_choose_deal_recipients=False)
        self.assertEqual(g.session.execute('deal_cards',count=1,recipients=[0]).code,'action_disabled')
        self.assertTrue(g.session.execute('deal_cards',count=1).success)
        self.assertEqual([len(p.hand) for p in g.players],[2,4,1])
        g=self.game(turn_draw_limit=0,block_draw_after_play=True)
        self.assertTrue(g.session.execute('play_card',card_index=0).success)
        self.assertTrue(g.session.execute('deal_cards',count=2,recipients=[0,2]).success)
        self.assertEqual(g.cards_drawn_this_turn,0)
        g=self.game();before=copy.deepcopy(g.capture_undo_state())
        with patch.object(g,'log_action',side_effect=ValueError('event failed')):
            self.assertFalse(g.session.execute('deal_cards',count=1,recipients=[0]).success)
        self.assertEqual(g.capture_undo_state(),before)

    def dialog(self,g):
        dialog=DealRecipientsUI(HandoffGUI(g,enabled=False));dialog.window=Mock()
        dialog.parameters={};dialog.snapshot=build_selection_snapshot(g);dialog.status=build_session_status(g)
        dialog.count=SimpleNamespace(get=lambda:'2')
        dialog.recipients={0:SimpleNamespace(get=lambda:False),1:SimpleNamespace(get=lambda:True),2:SimpleNamespace(get=lambda:True)}
        return dialog

    def test_gui_submit_and_stale_active_player_selection(self):
        g=self.game();dialog=self.dialog(g)
        self.assertTrue(dialog.submit().success)
        self.assertEqual([len(p.hand) for p in g.players],[1,5,2])
        g=self.game();dialog=self.dialog(g);g.left_players=[2]
        before=copy.deepcopy(g.capture_undo_state())
        with patch('portable_deck.ui.dealrecipientsui.messagebox.showwarning'):
            self.assertIsNone(dialog.submit())
        self.assertEqual(g.capture_undo_state(),before)
        g=self.game();dialog=self.dialog(g)
        dialog.recipients={0:SimpleNamespace(get=lambda:False)}
        with patch('portable_deck.ui.dealrecipientsui.messagebox.showwarning'):
            self.assertEqual(dialog.submit().code,'invalid_target')
        self.assertFalse(g.undo_stack)

    def test_save_legacy_restart_newdeal_presets_and_validation(self):
        g=self.game(allow_new_deal=True);g.session.execute('deal_cards',count=1,recipients=[0,2])
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'save.json';save_session(g,path)
            loaded=load_session(Game,path);self.assertTrue(loaded.allow_choose_deal_recipients)
            self.assertTrue(loaded.session.undo());self.assertEqual(len(loaded.players[0].hand),1)
            self.assertTrue(loaded.restart().allow_choose_deal_recipients)
            self.assertTrue(loaded.session.execute('new_deal').success);self.assertTrue(loaded.allow_choose_deal_recipients)
            original=json.loads(path.read_text(encoding='utf-8'))
            data=copy.deepcopy(original);data.pop('allow_choose_deal_recipients')
            path.write_text(json.dumps(data),encoding='utf-8')
            self.assertFalse(load_session(Game,path).allow_choose_deal_recipients)
            for value in [1,'true',None]:
                with self.assertRaises(ValueError):self.game(allow_choose_deal_recipients=value)
                with self.assertRaises(ValueError):validate_settings({'allow_choose_deal_recipients':value})
                data=copy.deepcopy(original);data['allow_choose_deal_recipients']=value
                path.write_text(json.dumps(data),encoding='utf-8')
                with self.assertRaises(ValueError):load_session(Game,path)
            preset=Path(folder)/'preset.json';settings=dict(num_players=3,enable_special_actions=True,
                allow_deal_cards=True,allow_choose_deal_recipients=True)
            self.assertTrue(load_preset(preset,save_preset(preset,settings)).settings['allow_choose_deal_recipients'])
        self.assertIn('Choose active recipients for fixed-count dealing',format_rules_overview(build_rules_overview(g)))

    def test_cli_headless_recipients_and_invalid_selection(self):
        args=['--players','3','--hand','0','--choose-deal-recipients','--json']
        with patch('portable_deck.cli.run_cli',return_value=0) as run:main(args)
        self.assertTrue(run.call_args.args[0].allow_choose_deal_recipients)
        self.assertTrue(run.call_args.args[0].allow_deal_cards)
        script=f"import sys;from portable_deck.cli import main;main({args!r});assert 'tkinter' not in sys.modules"
        result=subprocess.run([sys.executable,'-B','-c',script],input='deal 2 1 3\nshow\ndeal 1 1 1\ndeal 1 4\ndeal\nquit\n',
                              text=True,capture_output=True,timeout=30)
        self.assertEqual(result.returncode,0,result.stderr)
        lines=[json.loads(line) for line in result.stdout.splitlines()]
        status=next(line['view']['status'] for line in lines if line['type']=='view')
        self.assertEqual([p['card_count'] for p in status['players']],[2,0,2])
        self.assertEqual(sum(line.get('code')=='invalid_target' for line in lines),2)
        self.assertEqual(sum(line.get('type')=='error' for line in lines),1)
