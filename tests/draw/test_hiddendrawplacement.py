import copy
import json
import subprocess
import sys
import tempfile
import unittest
from dataclasses import asdict
from pathlib import Path
from unittest.mock import patch

from tests.draw import test_revealtotable
from tests.turns.test_turnhandoff import HandoffGUI
from portable_deck.core.game import Game
from portable_deck.core.revealtotable import place_draw_face_down
from portable_deck.core.actionerrors import ActionValidationError
from portable_deck.core.playerview import build_player_table_view
from portable_deck.core.playersessionview import build_player_session_view
from portable_deck.core.settingsvalidation import validate_settings
from portable_deck.core.rulesoverview import build_rules_overview, format_rules_overview
from portable_deck.app.sessionstorage import save_session, load_session
from portable_deck.app.settingspresets import save_preset, load_preset
from portable_deck.cli import main


class HiddenDrawPlacementTests(unittest.TestCase):
    def game(self, **options):
        defaults=dict(allow_place_draw_face_down=True,allow_reveal_to_table=False)
        defaults.update(options)
        return test_revealtotable.RevealToTableTests().game(**defaults)

    def test_batch_is_hidden_in_result_events_logs_and_every_player_view(self):
        g=self.game();before=copy.deepcopy(g.capture_undo_state())
        result=g.session.execute('place_draw_face_down',count=3)
        self.assertTrue(result.success);self.assertEqual(result.value,3)
        self.assertEqual([e['card'] for e in g.table_cards],['SECRET_0','SECRET_1','SECRET_2'])
        self.assertTrue(all(not e['face_up'] for e in g.table_cards))
        self.assertNotIn('SECRET',repr(result))
        self.assertNotIn('SECRET',repr(g.history)+repr(g.game_log))
        for viewer in range(3):
            self.assertTrue(all(card.card is None for card in build_player_table_view(g,viewer).cards))
            self.assertNotIn('SECRET',repr(asdict(build_player_session_view(g,viewer))))
        self.assertEqual((g.cards_drawn_this_turn,g.cards_played_this_turn),(0,0))
        self.assertEqual(len(g.undo_stack),1);g.session.checkpoint_callback.assert_called_once()
        self.assertTrue(g.session.undo());self.assertEqual(g.capture_undo_state(),before)

    def test_card_identity_becomes_public_only_after_authorized_flip(self):
        g=self.game(enable_flipping=True,allow_flip_table=True)
        self.assertTrue(g.session.execute('place_draw_face_down').success)
        self.assertIsNone(build_player_table_view(g,0).cards[0].card)
        result=g.session.execute('flip_table_card',card_index=0)
        self.assertTrue(result.success)
        self.assertEqual(build_player_table_view(g,1).cards[0].card,'SECRET_0')
        self.assertIn('SECRET_0',repr(result.events))
        self.assertTrue(g.session.undo())
        self.assertIsNone(build_player_table_view(g,1).cards[0].card)
        self.assertNotIn('SECRET',repr(g.history)+repr(g.game_log))

    def test_capacity_checked_before_any_card_and_invalid_counts(self):
        for options,count,code in [(dict(enable_table_limits=True,max_table_rows=1,max_table_columns=2),3,'table_full'),
                                    ({},13,'insufficient_cards')]:
            g=self.game(**options);before=copy.deepcopy(g.capture_undo_state())
            with patch.object(g.deck,'draw_card',wraps=g.deck.draw_card) as draw:
                self.assertEqual(g.session.execute('place_draw_face_down',count=count).code,code)
                with self.assertRaises(ActionValidationError):place_draw_face_down(g,count)
                draw.assert_not_called()
            self.assertEqual(g.capture_undo_state(),before)
        g=self.game();before=copy.deepcopy(g.capture_undo_state())
        for count in [0,-1,True,'2',2.5,None]:
            self.assertEqual(g.session.execute('place_draw_face_down',count=count).code,'invalid_count')
            self.assertEqual(g.capture_undo_state(),before)

    def test_named_source_layouts_and_permissions(self):
        for options in [dict(allow_positioned_play=True),dict(allow_play_in_front_of_players=True)]:
            g=self.game(**options);g.draw_piles.add('mine','Mine',['HIDDEN_A','HIDDEN_B'],owner=0)
            g.draw_piles.add('other','Other',['PRIVATE'],owner=1)
            self.assertEqual(g.session.execute('place_draw_face_down',draw_pile_id='other').code,'access_denied')
            self.assertTrue(g.session.execute('place_draw_face_down',count=2,draw_pile_id='mine').success)
            self.assertEqual(len({tuple(e['position']) for e in g.table_cards}),2)
            self.assertEqual(len(g.deck.flat_deck),12)
        for options in [dict(allow_place_draw_face_down=False),dict(enable_table=False),dict(enable_special_actions=False)]:
            self.assertEqual(self.game(**options).session.execute('place_draw_face_down').code,'action_disabled')

    def test_failed_second_event_rolls_back_without_leaking_and_no_auto_refill(self):
        g=self.game();before=copy.deepcopy(g.capture_undo_state());original=g.log_action;calls=[]
        def fail_second(*args,**kwargs):
            calls.append(1)
            if len(calls)==2:raise ValueError('event failed')
            return original(*args,**kwargs)
        with patch.object(g,'log_action',side_effect=fail_second):
            result=g.session.execute('place_draw_face_down',count=3)
        self.assertFalse(result.success);self.assertNotIn('SECRET',repr(result))
        self.assertEqual(g.capture_undo_state(),before)
        g=self.game(enable_linked_recycling=True,allow_recycle_discard_to_deck=True,
                    draw_pile_recycling={'main':dict(personal=False,pile_index=0,automatic=True)})
        g.deck.flat_deck.clear();g.discard_pile[:]=['RECYCLE']
        self.assertEqual(g.session.execute('place_draw_face_down').code,'empty_deck')
        self.assertEqual(g.discard_pile,['RECYCLE'])

    def test_gui_hidden_prompt_uses_capacity_and_cancel_changes_nothing(self):
        g=self.game(enable_table_limits=True,max_table_rows=1,max_table_columns=2);gui=HandoffGUI(g,enabled=False)
        with patch('tkinter.simpledialog.askinteger',return_value=2) as question:
            self.assertEqual(gui.place_draw_cards_face_down().value,2)
        self.assertEqual(question.call_args.kwargs['maxvalue'],2)
        self.assertEqual(question.call_args.args[0],'Place cards face down')
        g=self.game();gui=HandoffGUI(g,enabled=False);before=copy.deepcopy(g.capture_undo_state())
        with patch('tkinter.simpledialog.askinteger',return_value=None):self.assertIsNone(gui.place_draw_cards_face_down())
        self.assertEqual(g.capture_undo_state(),before)

    def test_save_legacy_restart_newdeal_presets_and_validation(self):
        g=self.game(allow_new_deal=True);g.session.execute('place_draw_face_down',count=2)
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'save.json';save_session(g,path)
            loaded=load_session(Game,path);self.assertTrue(loaded.allow_place_draw_face_down)
            self.assertTrue(all(card.card is None for card in build_player_table_view(loaded,0).cards))
            self.assertTrue(loaded.session.undo());self.assertFalse(loaded.table_cards)
            self.assertTrue(loaded.restart().allow_place_draw_face_down)
            self.assertTrue(loaded.session.execute('new_deal').success);self.assertTrue(loaded.allow_place_draw_face_down)
            original=json.loads(path.read_text(encoding='utf-8'))
            data=copy.deepcopy(original);data.pop('allow_place_draw_face_down')
            path.write_text(json.dumps(data),encoding='utf-8')
            self.assertFalse(load_session(Game,path).allow_place_draw_face_down)
            for value in [1,'true',None]:
                with self.assertRaises(ValueError):self.game(allow_place_draw_face_down=value)
                with self.assertRaises(ValueError):validate_settings({'allow_place_draw_face_down':value})
                data=copy.deepcopy(original);data['allow_place_draw_face_down']=value
                path.write_text(json.dumps(data),encoding='utf-8')
                with self.assertRaises(ValueError):load_session(Game,path)
            preset=Path(folder)/'preset.json';settings=dict(num_players=3,enable_special_actions=True,allow_place_draw_face_down=True)
            self.assertTrue(load_preset(preset,save_preset(preset,settings)).settings['allow_place_draw_face_down'])
        self.assertIn('Place top draw cards face down on the table',format_rules_overview(build_rules_overview(g)))

    def test_cli_headless_hidden_cards_never_appear_in_output(self):
        g=self.game();g.deck.flat_deck[:]=['UNIQUE_PRIVATE_A','UNIQUE_PRIVATE_B']
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'save.json';save_session(g,path)
            args=['--load',str(path),'--json']
            script=f"import sys;from portable_deck.cli import main;main({args!r});assert 'tkinter' not in sys.modules"
            result=subprocess.run([sys.executable,'-B','-c',script],input='place-hidden 2\nshow\nquit\n',
                                  text=True,capture_output=True,timeout=30)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertNotIn('UNIQUE_PRIVATE',result.stdout)
        lines=[json.loads(line) for line in result.stdout.splitlines()]
        self.assertTrue(any(line.get('action')=='place_draw_face_down' and line['success'] for line in lines))
        status=next(line['view']['status'] for line in lines if line['type']=='view')
        self.assertEqual(status['table_count'],2)
        with patch('portable_deck.cli.run_cli',return_value=0) as run:
            main(['--place-draw-face-down','--hand','0'])
        self.assertTrue(run.call_args.args[0].allow_place_draw_face_down)
