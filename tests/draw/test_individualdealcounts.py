import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from tests.draw import test_dealrecipients
from portable_deck.core.game import Game
from portable_deck.core.actionerrors import ActionValidationError
from portable_deck.core.settingsvalidation import validate_settings
from portable_deck.core.rulesoverview import build_rules_overview, format_rules_overview
from portable_deck.app.sessionstorage import save_session, load_session
from portable_deck.app.settingspresets import save_preset, load_preset
from portable_deck.cli import main


class IndividualDealCountTests(unittest.TestCase):
    def game(self, **options):
        options.setdefault('allow_individual_deal_counts',True)
        return test_dealrecipients.DealRecipientTests().game(**options)

    def test_unequal_round_robin_zero_fallback_one_undo_and_public_counts(self):
        g=self.game();before=copy.deepcopy(g.capture_undo_state())
        result=g.session.execute('deal_cards',count=2,recipients=[2,1,0],player_counts=[3,0,None])
        self.assertTrue(result.success);self.assertEqual(result.value,5)
        self.assertEqual(g.players[0].hand,['OLD0','SECRET_0','SECRET_2','SECRET_4'])
        self.assertEqual(len(g.players[1].hand),3)
        self.assertEqual(g.players[2].hand,['SECRET_1','SECRET_3'])
        self.assertEqual(result.events[-1]['individual_counts'],(('Player1',3),('Player3',2)))
        self.assertNotIn('SECRET',repr(result.events)+repr(result.messages))
        self.assertEqual(len(g.undo_stack),1);g.session.checkpoint_callback.assert_called_once()
        self.assertTrue(g.session.undo());self.assertEqual(g.capture_undo_state(),before)

    def test_subset_reverse_and_unselected_override_not_distributed(self):
        g=self.game();g.turn_direction=-1
        self.assertTrue(g.session.execute('deal_cards',count=1,recipients=[1,2],player_counts=[100,2,3]).success)
        self.assertEqual(g.players[0].hand,['OLD0'])
        self.assertEqual(g.players[2].hand,['SECRET_0','SECRET_2','SECRET_4'])
        self.assertEqual(g.players[1].hand[-2:],['SECRET_1','SECRET_3'])
        self.assertEqual(g.cards_drawn_this_turn,0)

    def test_invalid_zero_total_and_oversized_count_refuse_atomically(self):
        g=self.game();before=copy.deepcopy(g.capture_undo_state())
        for counts in [[0,0,0],[-1,None,None],[True,None,None],['2',None,None],[2.5,None,None],
                       [2,None],{},'3']:
            with self.subTest(counts=counts):
                self.assertEqual(g.session.execute('deal_cards',count=1,player_counts=counts).code,'invalid_count')
                self.assertEqual(g.capture_undo_state(),before)
        with patch.object(g.deck,'draw_card',wraps=g.deck.draw_card) as draw:
            self.assertEqual(g.session.execute('deal_cards',count=1,player_counts=[5,5,5]).code,'insufficient_cards')
            with self.assertRaises(ActionValidationError):g.deal_cards(1,player_counts=[5,5,5])
            draw.assert_not_called()
        self.assertFalse(g.undo_stack);self.assertEqual(g.capture_undo_state(),before)

    def test_permission_and_failed_distribution_rollback(self):
        for options in [dict(allow_individual_deal_counts=False),dict(allow_choose_deal_recipients=False)]:
            g=self.game(**options)
            self.assertEqual(g.session.execute('deal_cards',count=1,player_counts=[1,2,3]).code,'action_disabled')
            self.assertTrue(g.session.execute('deal_cards',count=1).success)
        g=self.game();before=copy.deepcopy(g.capture_undo_state())
        with patch.object(g,'log_action',side_effect=ValueError('event failed')):
            self.assertFalse(g.session.execute('deal_cards',count=1,player_counts=[1,2,3]).success)
        self.assertEqual(g.capture_undo_state(),before)

    def test_gui_individual_counts_with_blank_and_deselected_invalid_field(self):
        g=self.game();dialog=test_dealrecipients.DealRecipientTests().dialog(g)
        dialog.player_counts={0:SimpleNamespace(get=lambda:'bad'),1:SimpleNamespace(get=lambda:'3'),
                              2:SimpleNamespace(get=lambda:'')}
        self.assertTrue(dialog.submit().success)
        self.assertEqual([len(p.hand) for p in g.players],[1,6,2])
        g=self.game();dialog=test_dealrecipients.DealRecipientTests().dialog(g)
        dialog.player_counts={0:SimpleNamespace(get=lambda:''),1:SimpleNamespace(get=lambda:'bad'),
                              2:SimpleNamespace(get=lambda:'')}
        with patch('portable_deck.ui.dealrecipientsui.messagebox.showwarning'):
            self.assertIsNone(dialog.submit())
        self.assertFalse(g.undo_stack)

    def test_save_legacy_restart_newdeal_presets_and_validation(self):
        g=self.game(allow_new_deal=True);g.session.execute('deal_cards',count=1,player_counts=[1,2,3])
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'save.json';save_session(g,path)
            loaded=load_session(Game,path);self.assertTrue(loaded.allow_individual_deal_counts)
            self.assertTrue(loaded.session.undo());self.assertEqual(len(loaded.players[0].hand),1)
            self.assertTrue(loaded.restart().allow_individual_deal_counts)
            self.assertTrue(loaded.session.execute('new_deal').success);self.assertTrue(loaded.allow_individual_deal_counts)
            original=json.loads(path.read_text(encoding='utf-8'))
            data=copy.deepcopy(original);data.pop('allow_individual_deal_counts')
            path.write_text(json.dumps(data),encoding='utf-8')
            self.assertFalse(load_session(Game,path).allow_individual_deal_counts)
            for value in [1,'true',None]:
                with self.assertRaises(ValueError):self.game(allow_individual_deal_counts=value)
                with self.assertRaises(ValueError):validate_settings({'allow_individual_deal_counts':value})
                data=copy.deepcopy(original);data['allow_individual_deal_counts']=value
                path.write_text(json.dumps(data),encoding='utf-8')
                with self.assertRaises(ValueError):load_session(Game,path)
            preset=Path(folder)/'preset.json';settings=dict(num_players=3,enable_special_actions=True,
                allow_deal_cards=True,allow_choose_deal_recipients=True,allow_individual_deal_counts=True)
            self.assertTrue(load_preset(preset,save_preset(preset,settings)).settings['allow_individual_deal_counts'])
        self.assertIn('Individual card counts for deal recipients',format_rules_overview(build_rules_overview(g)))

    def test_cli_headless_individual_counts_and_bad_pairs(self):
        args=['--players','3','--hand','0','--individual-deal-counts','--json']
        with patch('portable_deck.cli.run_cli',return_value=0) as run:main(args)
        self.assertTrue(run.call_args.args[0].allow_individual_deal_counts)
        self.assertTrue(run.call_args.args[0].allow_choose_deal_recipients)
        self.assertTrue(run.call_args.args[0].allow_deal_cards)
        script=f"import sys;from portable_deck.cli import main;main({args!r});assert 'tkinter' not in sys.modules"
        result=subprocess.run([sys.executable,'-B','-c',script],
            input='deal-counts 1 3 2 0 3 2\nshow\ndeal-counts 1 1 1 2\ndeal-counts 1\ndeal-counts 4 2\nquit\n',
            text=True,capture_output=True,timeout=30)
        self.assertEqual(result.returncode,0,result.stderr)
        lines=[json.loads(line) for line in result.stdout.splitlines()]
        status=next(line['view']['status'] for line in lines if line['type']=='view')
        self.assertEqual([p['card_count'] for p in status['players']],[3,0,2])
        self.assertEqual(sum(line.get('code')=='invalid_target' for line in lines),1)
        self.assertEqual(sum(line.get('type')=='error' for line in lines),2)
