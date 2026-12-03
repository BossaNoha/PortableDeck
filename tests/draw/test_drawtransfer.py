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
from portable_deck.core.drawtransfer import transfer_draw_cards, draw_transfer_targets
from portable_deck.core.actionerrors import ActionValidationError
from portable_deck.core.actionavailability import action_availability
from portable_deck.core.selectionsnapshot import build_selection_snapshot
from portable_deck.core.settingsvalidation import validate_settings
from portable_deck.core.rulesoverview import build_rules_overview, format_rules_overview
from portable_deck.ui.drawtransferui import DrawTransferUI
from portable_deck.app.sessionstorage import save_session, load_session
from portable_deck.app.settingspresets import save_preset, load_preset
from portable_deck.cli import main


class DrawTransferTests(unittest.TestCase):
    def game(self, **options):
        options.setdefault('allow_transfer_draw_cards',True)
        g=test_turndrawlimit.TurnDrawLimitTests().game(**options)
        g.draw_piles.add('reserve','Reserve',['PRIVATE_DEST'])
        return g

    def test_top_and_bottom_preserve_block_order_one_undo_without_identity_leak(self):
        for end,expected in [('top',['SECRET_0','SECRET_1','PRIVATE_DEST']),
                             ('bottom',['PRIVATE_DEST','SECRET_0','SECRET_1'])]:
            g=self.game();before=copy.deepcopy(g.capture_undo_state())
            result=g.session.execute('transfer_draw_cards',count=2,target_pile_id='reserve',destination_end=end)
            self.assertTrue(result.success);self.assertEqual(result.value,2)
            self.assertEqual(g.draw_piles.get('reserve').cards,expected)
            self.assertEqual(g.deck.flat_deck[0],'SECRET_2')
            self.assertNotIn('SECRET',repr(result));self.assertNotIn('PRIVATE_DEST',repr(result))
            self.assertNotIn('SECRET',repr(g.history)+repr(g.game_log))
            self.assertEqual((g.cards_drawn_this_turn,g.cards_played_this_turn),(0,0))
            self.assertEqual(len(g.undo_stack),1);g.session.checkpoint_callback.assert_called_once()
            self.assertTrue(g.session.undo());self.assertEqual(g.capture_undo_state(),before)

    def test_named_to_main_empty_destination_and_access_rules(self):
        g=self.game();g.draw_piles.add('own','Own',['A','B'],owner=0)
        g.draw_piles.add('other','Other',['X'],owner=1)
        self.assertTrue(g.session.execute('transfer_draw_cards',count=2,draw_pile_id='own',target_pile_id='main').success)
        self.assertEqual(g.deck.flat_deck[:2],['A','B'])
        self.assertEqual(g.draw_piles.get('own').cards,[])
        self.assertEqual(g.session.execute('transfer_draw_cards',count=1,target_pile_id='other').code,'access_denied')
        self.assertEqual(g.session.execute('transfer_draw_cards',count=1,draw_pile_id='other',target_pile_id='main').code,'access_denied')
        self.assertNotIn('other',[p.id for p in draw_transfer_targets(g)])
        self.assertTrue(g.session.execute('transfer_draw_cards',count=1,target_pile_id='own').success)

    def test_invalid_inputs_same_pile_and_capacity_refuse_atomically(self):
        g=self.game();before=copy.deepcopy(g.capture_undo_state())
        for target in ['main','missing',None,True,[]]:
            self.assertFalse(g.session.execute('transfer_draw_cards',count=1,target_pile_id=target).success)
            self.assertEqual(g.capture_undo_state(),before)
        for end in ['middle',None,True,[]]:
            self.assertEqual(g.session.execute('transfer_draw_cards',count=1,target_pile_id='reserve',destination_end=end).code,'invalid_target')
        for count in [0,-1,True,'2',2.5,None]:
            self.assertEqual(g.session.execute('transfer_draw_cards',count=count,target_pile_id='reserve').code,'invalid_count')
        self.assertEqual(g.session.execute('transfer_draw_cards',count=13,target_pile_id='reserve').code,'insufficient_cards')
        with self.assertRaises(ActionValidationError):transfer_draw_cards(g,13,'reserve')
        self.assertEqual(g.capture_undo_state(),before);self.assertFalse(g.undo_stack)

    def test_flags_no_eligible_target_and_turn_rules(self):
        g=self.game(allow_transfer_draw_cards=False)
        self.assertEqual(g.session.execute('transfer_draw_cards',count=1,target_pile_id='reserve').code,'action_disabled')
        g=test_turndrawlimit.TurnDrawLimitTests().game(allow_transfer_draw_cards=True)
        self.assertEqual(action_availability(g,'transfer_draw_cards').code,'no_eligible_piles')
        g=self.game(turn_draw_limit=0,enable_turn_play_limit=True,turn_play_limit=0,block_draw_after_play=True)
        self.assertTrue(g.session.execute('transfer_draw_cards',count=2,target_pile_id='reserve').success)
        self.assertEqual((g.cards_drawn_this_turn,g.cards_played_this_turn),(0,0))

    def test_no_automatic_refill_and_failed_event_rollback(self):
        g=self.game(enable_linked_recycling=True,allow_recycle_discard_to_deck=True,
                    draw_pile_recycling={'main':dict(personal=False,pile_index=0,automatic=True)})
        g.deck.flat_deck.clear();g.discard_pile[:]=['RECYCLE']
        before=copy.deepcopy(g.capture_undo_state())
        self.assertEqual(g.session.execute('transfer_draw_cards',count=1,target_pile_id='reserve').code,'empty_deck')
        self.assertEqual(g.capture_undo_state(),before)
        g=self.game();before=copy.deepcopy(g.capture_undo_state())
        with patch.object(g,'log_action',side_effect=ValueError('event failed')):
            self.assertFalse(g.session.execute('transfer_draw_cards',count=2,target_pile_id='reserve').success)
        self.assertEqual(g.capture_undo_state(),before)

    def test_gui_target_end_and_stale_target_options(self):
        def dialog(g):
            d=DrawTransferUI(HandoffGUI(g,enabled=False));d.window=Mock()
            d.parameters={};d.source='main';d.snapshot=build_selection_snapshot(g);d.destinations=draw_transfer_targets(g)
            d.count=SimpleNamespace(get=lambda:'2');d.destination=SimpleNamespace(current=lambda:0)
            d.destination_end=SimpleNamespace(get=lambda:'bottom')
            return d
        g=self.game();d=dialog(g);self.assertTrue(d.submit().success)
        self.assertEqual(g.draw_piles.get('reserve').cards,['PRIVATE_DEST','SECRET_0','SECRET_1'])
        g=self.game();d=dialog(g);g.draw_piles.add('new','New',[])
        before=copy.deepcopy(g.capture_undo_state())
        with patch('portable_deck.ui.drawtransferui.messagebox.showwarning'):
            self.assertIsNone(d.submit())
        self.assertEqual(g.capture_undo_state(),before)

    def test_save_legacy_restart_newdeal_presets_and_validation(self):
        g=self.game(allow_new_deal=True);g.session.execute('transfer_draw_cards',count=2,target_pile_id='reserve')
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'save.json';save_session(g,path)
            loaded=load_session(Game,path);self.assertTrue(loaded.allow_transfer_draw_cards)
            self.assertEqual(loaded.draw_piles.get('reserve').cards[:2],['SECRET_0','SECRET_1'])
            self.assertTrue(loaded.session.undo());self.assertEqual(loaded.draw_piles.get('reserve').cards,['PRIVATE_DEST'])
            self.assertTrue(loaded.restart().allow_transfer_draw_cards)
            self.assertTrue(loaded.session.execute('new_deal').success);self.assertTrue(loaded.allow_transfer_draw_cards)
            original=json.loads(path.read_text(encoding='utf-8'))
            data=copy.deepcopy(original);data.pop('allow_transfer_draw_cards')
            path.write_text(json.dumps(data),encoding='utf-8')
            self.assertFalse(load_session(Game,path).allow_transfer_draw_cards)
            for value in [1,'true',None]:
                with self.assertRaises(ValueError):self.game(allow_transfer_draw_cards=value)
                with self.assertRaises(ValueError):validate_settings({'allow_transfer_draw_cards':value})
                data=copy.deepcopy(original);data['allow_transfer_draw_cards']=value
                path.write_text(json.dumps(data),encoding='utf-8')
                with self.assertRaises(ValueError):load_session(Game,path)
            preset=Path(folder)/'preset.json';settings=dict(num_players=3,enable_special_actions=True,allow_transfer_draw_cards=True)
            self.assertTrue(load_preset(preset,save_preset(preset,settings)).settings['allow_transfer_draw_cards'])
        self.assertIn('Transfer top cards between accessible draw piles',format_rules_overview(build_rules_overview(g)))

    def test_cli_headless_transfer_has_no_card_identity_output(self):
        g=self.game()
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'save.json';save_session(g,path);args=['--load',str(path),'--json']
            script=f"import sys;from portable_deck.cli import main;main({args!r});assert 'tkinter' not in sys.modules"
            result=subprocess.run([sys.executable,'-B','-c',script],input='transfer-draw 2 reserve bottom\nshow\nundo\nquit\n',
                                  text=True,capture_output=True,timeout=30)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertNotIn('SECRET',result.stdout);self.assertNotIn('PRIVATE_DEST',result.stdout)
        lines=[json.loads(line) for line in result.stdout.splitlines()]
        self.assertTrue(any(line.get('action')=='transfer_draw_cards' and line['success'] for line in lines))
        with patch('portable_deck.cli.run_cli',return_value=0) as run:main(['--transfer-draw-cards','--hand','0'])
        self.assertTrue(run.call_args.args[0].allow_transfer_draw_cards)
