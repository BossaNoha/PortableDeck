import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from tests.turns import test_turndrawlimit
from tests.turns.test_turnhandoff import HandoffGUI
from portable_deck.core.game import Game
from portable_deck.core.pilereturn import return_personal_cards
from portable_deck.core.piletransfer import accessible_pile_options, transfer_source_view
from portable_deck.core.drawpiles import draw_pile_options
from portable_deck.core.actionerrors import ActionValidationError
from portable_deck.core.selectionsnapshot import build_selection_snapshot
from portable_deck.core.settingsvalidation import validate_settings
from portable_deck.core.rulesoverview import build_rules_overview, format_rules_overview
from portable_deck.ui.personalcardtransferui import PersonalCardTransferUI
from portable_deck.app.sessionstorage import save_session, load_session
from portable_deck.app.settingspresets import save_preset, load_preset
from portable_deck.cli import main


class PersonalReturnTests(unittest.TestCase):
    def game(self, **options):
        defaults=dict(allow_return_personal_cards=True,enable_personal_piles=True)
        defaults.update(options)
        g=test_turndrawlimit.TurnDrawLimitTests().game(**defaults)
        g.personal_piles[0][0][:]=['PILE_A','PILE_B','PILE_C','PILE_D']
        g.draw_piles.add('reserve','Reserve',['DEST'])
        return g

    def test_selected_top_first_block_single_undo_and_count_only_events(self):
        for end,expected in [('top',['PILE_C','PILE_A','DEST']),('bottom',['DEST','PILE_C','PILE_A'])]:
            g=self.game();before=copy.deepcopy(g.capture_undo_state())
            result=g.session.execute('return_personal_cards',owner=0,pile_index=0,card_indices=[0,2],
                                     draw_pile_id='reserve',destination_end=end)
            self.assertTrue(result.success);self.assertEqual(result.value,2)
            self.assertEqual(g.draw_piles.get('reserve').cards,expected)
            self.assertEqual(g.personal_piles[0][0],['PILE_B','PILE_D'])
            self.assertNotIn('PILE_A',repr(result));self.assertNotIn('PILE_C',repr(result))
            self.assertEqual((g.cards_drawn_this_turn,g.cards_played_this_turn),(0,0))
            self.assertEqual(len(g.undo_stack),1);g.session.checkpoint_callback.assert_called_once()
            self.assertTrue(g.session.undo());self.assertEqual(g.capture_undo_state(),before)

    def test_accessible_other_pile_and_private_draw_target(self):
        g=self.game(personal_pile_settings=[[{}],[{'access':'everyone'}]])
        g.personal_piles[1][0][:]=['OTHER_A','OTHER_B']
        self.assertTrue(g.session.execute('return_personal_cards',owner=1,pile_index=0,card_indices=[1]).success)
        self.assertEqual(g.deck.flat_deck[0],'OTHER_B')
        self.assertEqual(g.personal_piles[1][0],['OTHER_A'])
        g=self.game();g.personal_piles[1][0][:]=['PRIVATE'];before=copy.deepcopy(g.capture_undo_state())
        self.assertEqual(g.session.execute('return_personal_cards',owner=1,pile_index=0,card_indices=[0]).code,'access_denied')
        g.draw_piles.add('other','Other',[],owner=1)
        self.assertEqual(g.session.execute('return_personal_cards',owner=0,pile_index=0,card_indices=[0],draw_pile_id='other').code,'access_denied')
        self.assertEqual(g.personal_piles[0][0],before['personal_piles'][0][0])

    def test_invalid_selection_piles_end_and_stale_source_are_atomic(self):
        g=self.game();before=copy.deepcopy(g.capture_undo_state())
        for indices in [[],[0,0],[-1],[4],[True],['0'],{},None]:
            self.assertEqual(g.session.execute('return_personal_cards',owner=0,pile_index=0,card_indices=indices).code,'invalid_selection')
            self.assertEqual(g.capture_undo_state(),before)
        for owner,pile in [(True,0),(0,False),(-1,0),(0,99),(99,0)]:
            self.assertEqual(g.session.execute('return_personal_cards',owner=owner,pile_index=pile,card_indices=[0]).code,'invalid_pile')
        self.assertEqual(g.session.execute('return_personal_cards',owner=0,pile_index=0,card_indices=[0],destination_end='middle').code,'invalid_target')
        self.assertEqual(g.session.execute('return_personal_cards',owner=0,pile_index=0,card_indices=[0],expected_source=['OLD']).code,'stale_pile')
        with self.assertRaises(ActionValidationError):return_personal_cards(g,0,0,[0],expected_source=['OLD'])
        self.assertEqual(g.capture_undo_state(),before);self.assertFalse(g.undo_stack)

    def test_flags_turn_limits_and_failed_event_rollback(self):
        for options in [dict(allow_return_personal_cards=False),dict(enable_table=False),dict(enable_personal_piles=False),dict(enable_special_actions=False)]:
            self.assertEqual(self.game(**options).session.execute('return_personal_cards',owner=0,pile_index=0,card_indices=[0]).code,'action_disabled')
        g=self.game(turn_draw_limit=0,enable_turn_play_limit=True,turn_play_limit=0,block_draw_after_play=True)
        self.assertTrue(g.session.execute('return_personal_cards',owner=0,pile_index=0,card_indices=[0]).success)
        self.assertEqual((g.cards_drawn_this_turn,g.cards_played_this_turn),(0,0))
        g=self.game();before=copy.deepcopy(g.capture_undo_state())
        with patch.object(g,'log_action',side_effect=ValueError('event failed')):
            self.assertFalse(g.session.execute('return_personal_cards',owner=0,pile_index=0,card_indices=[0,2]).success)
        self.assertEqual(g.capture_undo_state(),before)

    def dialog(self,g):
        d=PersonalCardTransferUI(HandoffGUI(g,enabled=False),'return_personal_cards')
        d.snapshot=build_selection_snapshot(g);d.sources=accessible_pile_options(g)
        d.view=transfer_source_view(g,0,0,action='return_personal_cards')
        d.targets=draw_pile_options(g);d.source_choice=SimpleNamespace(current=lambda:0)
        d.target_choice=SimpleNamespace(current=lambda:1);d.destination_end=SimpleNamespace(get=lambda:'bottom')
        d.cards=SimpleNamespace(curselection=lambda:(1,3))
        return d

    def test_existing_card_selector_maps_top_first_rows_and_rechecks_source(self):
        g=self.game();d=self.dialog(g)
        self.assertTrue(d.transfer().success)
        self.assertEqual(g.draw_piles.get('reserve').cards,['DEST','PILE_C','PILE_A'])
        g=self.game();d=self.dialog(g);g.personal_piles[0][0].reverse()
        before=copy.deepcopy(g.capture_undo_state())
        with patch('portable_deck.ui.personalcardtransferui.messagebox.showwarning'):
            self.assertEqual(d.transfer().code,'stale_pile')
        self.assertEqual(g.capture_undo_state(),before)

    def test_save_legacy_restart_newdeal_presets_and_validation(self):
        g=self.game(allow_new_deal=True);g.session.execute('return_personal_cards',owner=0,pile_index=0,card_indices=[0,2],draw_pile_id='reserve')
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'save.json';save_session(g,path)
            loaded=load_session(Game,path);self.assertTrue(loaded.allow_return_personal_cards)
            self.assertEqual(loaded.draw_piles.get('reserve').cards[:2],['PILE_C','PILE_A'])
            self.assertTrue(loaded.session.undo());self.assertEqual(len(loaded.personal_piles[0][0]),4)
            self.assertTrue(loaded.restart().allow_return_personal_cards)
            self.assertTrue(loaded.session.execute('new_deal').success);self.assertTrue(loaded.allow_return_personal_cards)
            original=json.loads(path.read_text(encoding='utf-8'))
            data=copy.deepcopy(original);data.pop('allow_return_personal_cards')
            path.write_text(json.dumps(data),encoding='utf-8')
            self.assertFalse(load_session(Game,path).allow_return_personal_cards)
            for value in [1,'true',None]:
                with self.assertRaises(ValueError):self.game(allow_return_personal_cards=value)
                with self.assertRaises(ValueError):validate_settings({'allow_return_personal_cards':value})
                data=copy.deepcopy(original);data['allow_return_personal_cards']=value
                path.write_text(json.dumps(data),encoding='utf-8')
                with self.assertRaises(ValueError):load_session(Game,path)
            preset=Path(folder)/'preset.json';settings=dict(num_players=3,enable_special_actions=True,allow_return_personal_cards=True)
            self.assertTrue(load_preset(preset,save_preset(preset,settings)).settings['allow_return_personal_cards'])
        self.assertIn('Return selected personal-pile cards to a draw pile',format_rules_overview(build_rules_overview(g)))

    def test_cli_headless_top_first_order_and_count_only_event(self):
        g=self.game()
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'save.json';save_session(g,path);args=['--load',str(path),'--json']
            script=f"import sys;from portable_deck.cli import main;main({args!r});assert 'tkinter' not in sys.modules"
            result=subprocess.run([sys.executable,'-B','-c',script],input='source reserve\nreturn-pile 1 1 bottom 1 3\nshow\nquit\n',
                                  text=True,capture_output=True,timeout=30)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertNotIn('PILE_A',result.stdout);self.assertNotIn('PILE_C',result.stdout)
        lines=[json.loads(line) for line in result.stdout.splitlines()]
        self.assertTrue(any(line.get('action')=='return_personal_cards' and line['success'] for line in lines))
        with patch('portable_deck.cli.run_cli',return_value=0) as run:main(['--return-personal-cards','--hand','0'])
        self.assertTrue(run.call_args.args[0].allow_return_personal_cards)
        self.assertTrue(run.call_args.args[0].enable_personal_piles)
