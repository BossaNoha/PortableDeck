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
from portable_deck.core.drawdiscard import discard_draw_cards
from portable_deck.core.actionerrors import ActionValidationError
from portable_deck.core.pileoptions import discard_destinations
from portable_deck.core.selectionsnapshot import build_selection_snapshot
from portable_deck.core.settingsvalidation import validate_settings
from portable_deck.core.rulesoverview import build_rules_overview, format_rules_overview
from portable_deck.ui.drawdiscardui import DrawDiscardUI
from portable_deck.app.sessionstorage import save_session, load_session
from portable_deck.app.settingspresets import save_preset, load_preset
from portable_deck.cli import main


class DrawDiscardTests(unittest.TestCase):
    def game(self, **options):
        options.setdefault('allow_discard_draw_cards',True)
        return test_turndrawlimit.TurnDrawLimitTests().game(**options)

    def test_public_top_first_destination_and_single_undo_checkpoint(self):
        g=self.game(shared_discard_pile_count=2);g.discard_piles[1][:]=['OLD']
        before=copy.deepcopy(g.capture_undo_state())
        result=g.session.execute('discard_draw_cards',count=3,pile_index=1)
        self.assertTrue(result.success);self.assertEqual(result.value,3)
        self.assertEqual(g.discard_piles[1],['OLD','SECRET_0','SECRET_1','SECRET_2'])
        self.assertEqual(g.discard_piles[0],[]);self.assertFalse(any(p.hand for p in g.players))
        self.assertEqual(len(result.events),3);self.assertIn('SECRET_2',repr(result.messages))
        self.assertEqual((g.cards_drawn_this_turn,g.cards_played_this_turn),(0,0))
        self.assertEqual(len(g.undo_stack),1);g.session.checkpoint_callback.assert_called_once()
        self.assertTrue(g.session.undo());self.assertEqual(g.capture_undo_state(),before)

    def test_named_source_and_current_players_personal_destination(self):
        g=self.game(personal_discard_pile_count=2)
        g.draw_piles.add('mine','Mine',['A','B'],owner=0)
        g.draw_piles.add('other','Other',['PRIVATE'],owner=1)
        self.assertEqual(g.session.execute('discard_draw_cards',count=1,draw_pile_id='other').code,'access_denied')
        self.assertTrue(g.session.execute('discard_draw_cards',count=2,draw_pile_id='mine',personal=True,pile_index=1).success)
        self.assertEqual(g.personal_discard_piles[0][1],['A','B'])
        self.assertEqual(g.personal_discard_piles[1][1],[])
        self.assertEqual(len(g.deck.flat_deck),12)

    def test_capacity_and_invalid_destinations_checked_before_first_draw(self):
        g=self.game();before=copy.deepcopy(g.capture_undo_state())
        with patch.object(g.deck,'draw_card',wraps=g.deck.draw_card) as draw:
            self.assertEqual(g.session.execute('discard_draw_cards',count=13).code,'insufficient_cards')
            with self.assertRaises(ActionValidationError):discard_draw_cards(g,13)
            for index,personal in [(-1,False),(99,False),(0,True),(True,False),(0,'true')]:
                self.assertEqual(g.session.execute('discard_draw_cards',count=1,pile_index=index,personal=personal).code,'invalid_pile')
            draw.assert_not_called()
        self.assertEqual(g.capture_undo_state(),before);self.assertFalse(g.undo_stack)
        for count in [0,-1,True,'2',2.5,None]:
            self.assertEqual(g.session.execute('discard_draw_cards',count=count).code,'invalid_count')
            self.assertEqual(g.capture_undo_state(),before)

    def test_flags_turn_limits_and_no_automatic_recycling(self):
        for options in [dict(allow_discard_draw_cards=False),dict(enable_special_actions=False),dict(enable_discard_pile=False)]:
            self.assertEqual(self.game(**options).session.execute('discard_draw_cards',count=1).code,'action_disabled')
        g=self.game(turn_draw_limit=0,enable_turn_play_limit=True,turn_play_limit=0,block_draw_after_play=True)
        self.assertTrue(g.session.execute('discard_draw_cards',count=2).success)
        g=self.game(enable_linked_recycling=True,allow_recycle_discard_to_deck=True,
                    draw_pile_recycling={'main':dict(personal=False,pile_index=0,automatic=True)})
        g.deck.flat_deck.clear();g.discard_pile[:]=['OLD']
        before=copy.deepcopy(g.capture_undo_state())
        self.assertEqual(g.session.execute('discard_draw_cards',count=1).code,'empty_deck')
        self.assertEqual(g.capture_undo_state(),before)

    def test_failed_second_event_rolls_back_entire_batch(self):
        g=self.game();before=copy.deepcopy(g.capture_undo_state());original=g.log_action;calls=[]
        def fail_second(*args,**kwargs):
            calls.append(1)
            if len(calls)==2:raise ValueError('event failed')
            return original(*args,**kwargs)
        with patch.object(g,'log_action',side_effect=fail_second):
            self.assertFalse(g.session.execute('discard_draw_cards',count=3).success)
        self.assertEqual(g.capture_undo_state(),before);self.assertFalse(g.undo_stack)

    def dialog(self,g):
        dialog=DrawDiscardUI(HandoffGUI(g,enabled=False));dialog.window=Mock()
        dialog.parameters={};dialog.snapshot=build_selection_snapshot(g)
        dialog.destinations=discard_destinations(g,0)
        dialog.count=SimpleNamespace(get=lambda:'2');dialog.destination=SimpleNamespace(current=lambda:1)
        return dialog

    def test_gui_selected_destination_and_changed_turn_or_piles(self):
        g=self.game(personal_discard_pile_count=1);dialog=self.dialog(g)
        self.assertTrue(dialog.submit().success);self.assertEqual(g.personal_discard_piles[0][0],['SECRET_0','SECRET_1'])
        g=self.game(personal_discard_pile_count=1);dialog=self.dialog(g);g.discard_piles.append([])
        before=copy.deepcopy(g.capture_undo_state())
        with patch('portable_deck.ui.drawdiscardui.messagebox.showwarning'):
            self.assertIsNone(dialog.submit())
        self.assertEqual(g.capture_undo_state(),before)
        g=self.game();dialog=self.dialog(g);dialog.destination=SimpleNamespace(current=lambda:-1)
        with patch('portable_deck.ui.drawdiscardui.messagebox.showwarning'):
            self.assertIsNone(dialog.submit())
        self.assertFalse(g.undo_stack)

    def test_save_legacy_restart_newdeal_presets_and_validation(self):
        g=self.game(allow_new_deal=True);g.session.execute('discard_draw_cards',count=2)
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'save.json';save_session(g,path)
            loaded=load_session(Game,path);self.assertTrue(loaded.allow_discard_draw_cards)
            self.assertEqual(loaded.discard_pile,['SECRET_0','SECRET_1'])
            self.assertTrue(loaded.session.undo());self.assertFalse(loaded.discard_pile)
            self.assertTrue(loaded.restart().allow_discard_draw_cards)
            self.assertTrue(loaded.session.execute('new_deal').success);self.assertTrue(loaded.allow_discard_draw_cards)
            original=json.loads(path.read_text(encoding='utf-8'))
            data=copy.deepcopy(original);data.pop('allow_discard_draw_cards')
            path.write_text(json.dumps(data),encoding='utf-8')
            self.assertFalse(load_session(Game,path).allow_discard_draw_cards)
            for value in [1,'true',None]:
                with self.assertRaises(ValueError):self.game(allow_discard_draw_cards=value)
                with self.assertRaises(ValueError):validate_settings({'allow_discard_draw_cards':value})
                data=copy.deepcopy(original);data['allow_discard_draw_cards']=value
                path.write_text(json.dumps(data),encoding='utf-8')
                with self.assertRaises(ValueError):load_session(Game,path)
            preset=Path(folder)/'preset.json';settings=dict(num_players=3,enable_special_actions=True,allow_discard_draw_cards=True)
            self.assertTrue(load_preset(preset,save_preset(preset,settings)).settings['allow_discard_draw_cards'])
        self.assertIn('Move top draw cards directly to a discard pile',format_rules_overview(build_rules_overview(g)))

    def test_cli_headless_flag_and_command(self):
        args=['--players','2','--hand','0','--discard-draw-cards','--json']
        with patch('portable_deck.cli.run_cli',return_value=0) as run:main(args)
        self.assertTrue(run.call_args.args[0].allow_discard_draw_cards)
        script=f"import sys;from portable_deck.cli import main;main({args!r});assert 'tkinter' not in sys.modules"
        result=subprocess.run([sys.executable,'-B','-c',script],input='discard-draw 2 shared 1\nshow\nundo\nquit\n',
                              text=True,capture_output=True,timeout=30)
        self.assertEqual(result.returncode,0,result.stderr)
        lines=[json.loads(line) for line in result.stdout.splitlines()]
        self.assertTrue(any(line.get('action')=='discard_draw_cards' and line['success'] for line in lines))
        status=next(line['view']['status'] for line in lines if line['type']=='view')
        self.assertEqual(status['discard_piles'][0]['card_count'],2)
        self.assertEqual([p['card_count'] for p in status['players']],[0,0])
