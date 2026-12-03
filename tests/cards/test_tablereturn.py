import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from tests.turns import test_turndrawlimit
from tests.turns.test_turnhandoff import HandoffGUI
from portable_deck.core.game import Game
from portable_deck.core.tablereturn import return_table_cards
from portable_deck.core.actionerrors import ActionValidationError
from portable_deck.core.drawpiles import draw_pile_options
from portable_deck.core.playerview import build_player_table_view
from portable_deck.core.selectionsnapshot import build_selection_snapshot
from portable_deck.core.settingsvalidation import validate_settings
from portable_deck.core.rulesoverview import build_rules_overview, format_rules_overview
from portable_deck.ui.tablereturnui import TableReturnUI
from portable_deck.app.sessionstorage import save_session, load_session
from portable_deck.app.settingspresets import save_preset, load_preset
from portable_deck.cli import main


class TableReturnTests(unittest.TestCase):
    def game(self, **options):
        options.setdefault('allow_return_table_cards',True)
        g=test_turndrawlimit.TurnDrawLimitTests().game(**options)
        g.table_cards[:]=[dict(card='NEVER_DISPLAY_A',player='P',face_up=False,position=[0,0]),
                         dict(card='PUBLIC',player='P',face_up=True,position=[0,1]),
                         dict(card='NEVER_DISPLAY_B',player='P',face_up=False,position=[0,2])]
        g.draw_piles.add('reserve','Reserve',['DEST'])
        return g

    def test_selected_model_order_top_bottom_single_undo_and_hidden_results(self):
        for end,expected in [('top',['NEVER_DISPLAY_A','NEVER_DISPLAY_B','DEST']),
                             ('bottom',['DEST','NEVER_DISPLAY_A','NEVER_DISPLAY_B'])]:
            g=self.game();before=copy.deepcopy(g.capture_undo_state())
            result=g.session.execute('return_table_cards',card_indices=[2,0],draw_pile_id='reserve',destination_end=end)
            self.assertTrue(result.success);self.assertEqual(result.value,2)
            self.assertEqual(g.draw_piles.get('reserve').cards,expected)
            self.assertEqual([e['card'] for e in g.table_cards],['PUBLIC'])
            self.assertNotIn('NEVER_DISPLAY',repr(result))
            self.assertEqual((g.cards_drawn_this_turn,g.cards_played_this_turn),(0,0))
            self.assertEqual(len(g.undo_stack),1);g.session.checkpoint_callback.assert_called_once()
            self.assertTrue(g.session.undo());self.assertEqual(g.capture_undo_state(),before)

    def test_single_card_empty_target_access_and_flags(self):
        g=self.game();g.draw_piles.add('empty','Empty',[],owner=0)
        g.draw_piles.add('other','Other',[],owner=1)
        self.assertEqual(g.session.execute('return_table_cards',card_indices=[0],draw_pile_id='other').code,'access_denied')
        self.assertTrue(g.session.execute('return_table_cards',card_indices=[0],draw_pile_id='empty').success)
        self.assertEqual(g.draw_piles.get('empty').cards,['NEVER_DISPLAY_A'])
        for options in [dict(allow_return_table_cards=False),dict(enable_table=False),dict(enable_special_actions=False)]:
            self.assertEqual(self.game(**options).session.execute('return_table_cards',card_indices=[0]).code,'action_disabled')
        g=self.game();g.table_cards.clear()
        self.assertEqual(g.session.execute('return_table_cards',card_indices=[0]).code,'empty_table')

    def test_invalid_selection_destination_and_stale_revision_are_atomic(self):
        g=self.game();before=copy.deepcopy(g.capture_undo_state())
        for indices in [[],[0,0],[-1],[3],[True],['0'],{},None]:
            self.assertEqual(g.session.execute('return_table_cards',card_indices=indices).code,'invalid_selection')
            self.assertEqual(g.capture_undo_state(),before)
        self.assertEqual(g.session.execute('return_table_cards',card_indices=[0],destination_end='middle').code,'invalid_target')
        revision=build_selection_snapshot(g).table_revision;g.table_cards[0]['position']=[1,0]
        changed=copy.deepcopy(g.capture_undo_state())
        self.assertEqual(g.session.execute('return_table_cards',card_indices=[0],expected_table_revision=revision).code,'stale_table')
        with self.assertRaises(ActionValidationError):return_table_cards(g,[0],expected_table_revision=revision)
        self.assertEqual(g.capture_undo_state(),changed);self.assertFalse(g.undo_stack)

    def test_layout_preserves_remaining_positions_and_does_not_consume_turn_budget(self):
        for options in [dict(allow_positioned_play=True),dict(allow_play_in_front_of_players=True),dict(allow_move_cards_on_table=True)]:
            g=self.game(turn_draw_limit=0,enable_turn_play_limit=True,turn_play_limit=0,
                        block_draw_after_play=True,**options)
            self.assertTrue(g.session.execute('return_table_cards',card_indices=[0,2]).success)
            self.assertEqual(g.table_cards[0]['position'],[0,1])
            self.assertEqual((g.cards_drawn_this_turn,g.cards_played_this_turn),(0,0))

    def test_failed_event_restores_table_orientation_and_draw_order(self):
        g=self.game();before=copy.deepcopy(g.capture_undo_state())
        with patch.object(g,'log_action',side_effect=ValueError('event failed')):
            self.assertFalse(g.session.execute('return_table_cards',card_indices=[0,2]).success)
        self.assertEqual(g.capture_undo_state(),before);self.assertFalse(g.undo_stack)

    def dialog(self,g):
        d=TableReturnUI(HandoffGUI(g,enabled=False));d.window=Mock()
        d.snapshot=build_selection_snapshot(g);d.slots=build_player_table_view(g,0).cards
        d.destinations=draw_pile_options(g);d.destination=SimpleNamespace(current=lambda:1)
        d.destination_end=SimpleNamespace(get=lambda:'bottom');d.cards=SimpleNamespace(curselection=lambda:(0,2))
        return d

    def test_gui_hidden_slots_submit_and_changed_table(self):
        g=self.game();dialog=self.dialog(g)
        self.assertIsNone(dialog.slots[0].card);self.assertIsNone(dialog.slots[2].card)
        self.assertTrue(dialog.submit().success)
        self.assertEqual(g.draw_piles.get('reserve').cards,['DEST','NEVER_DISPLAY_A','NEVER_DISPLAY_B'])
        g=self.game();dialog=self.dialog(g);g.table_cards.reverse();before=copy.deepcopy(g.capture_undo_state())
        with patch('portable_deck.ui.tablereturnui.messagebox.showwarning'):
            self.assertIsNone(dialog.submit())
        self.assertEqual(g.capture_undo_state(),before)

    def test_save_legacy_restart_newdeal_presets_and_validation(self):
        g=self.game(allow_new_deal=True);g.session.execute('return_table_cards',card_indices=[0,2],draw_pile_id='reserve')
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'save.json';save_session(g,path)
            loaded=load_session(Game,path);self.assertTrue(loaded.allow_return_table_cards)
            self.assertEqual(loaded.draw_piles.get('reserve').cards[:2],['NEVER_DISPLAY_A','NEVER_DISPLAY_B'])
            self.assertTrue(loaded.session.undo());self.assertEqual(len(loaded.table_cards),3)
            self.assertFalse(loaded.table_cards[0]['face_up'])
            self.assertTrue(loaded.restart().allow_return_table_cards)
            self.assertTrue(loaded.session.execute('new_deal').success);self.assertTrue(loaded.allow_return_table_cards)
            original=json.loads(path.read_text(encoding='utf-8'))
            data=copy.deepcopy(original);data.pop('allow_return_table_cards')
            path.write_text(json.dumps(data),encoding='utf-8')
            self.assertFalse(load_session(Game,path).allow_return_table_cards)
            for value in [1,'true',None]:
                with self.assertRaises(ValueError):self.game(allow_return_table_cards=value)
                with self.assertRaises(ValueError):validate_settings({'allow_return_table_cards':value})
                data=copy.deepcopy(original);data['allow_return_table_cards']=value
                path.write_text(json.dumps(data),encoding='utf-8')
                with self.assertRaises(ValueError):load_session(Game,path)
            preset=Path(folder)/'preset.json';settings=dict(num_players=3,enable_special_actions=True,allow_return_table_cards=True)
            self.assertTrue(load_preset(preset,save_preset(preset,settings)).settings['allow_return_table_cards'])
        self.assertIn('Return selected table cards to a draw pile',format_rules_overview(build_rules_overview(g)))

    def test_cli_headless_hidden_cards_do_not_leak(self):
        g=self.game()
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'save.json';save_session(g,path);args=['--load',str(path),'--json']
            script=f"import sys;from portable_deck.cli import main;main({args!r});assert 'tkinter' not in sys.modules"
            result=subprocess.run([sys.executable,'-B','-c',script],input='source reserve\nreturn-table bottom 1 3\nshow\nquit\n',
                                  text=True,capture_output=True,timeout=30)
        self.assertEqual(result.returncode,0,result.stderr);self.assertNotIn('NEVER_DISPLAY',result.stdout)
        lines=[json.loads(line) for line in result.stdout.splitlines()]
        self.assertTrue(any(line.get('action')=='return_table_cards' and line['success'] for line in lines))
        status=next(line['view']['status'] for line in lines if line['type']=='view')
        self.assertEqual(status['table_count'],1)
        with patch('portable_deck.cli.run_cli',return_value=0) as run:main(['--return-table-cards','--hand','0'])
        self.assertTrue(run.call_args.args[0].allow_return_table_cards)
