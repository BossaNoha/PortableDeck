import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tests.draw import test_revealtotable
from tests.turns.test_turnhandoff import HandoffGUI
from portable_deck.core.game import Game
from portable_deck.core.revealtotable import reveal_many_to_table, reveal_capacity
from portable_deck.core.actionerrors import ActionValidationError
from portable_deck.core.settingsvalidation import validate_settings
from portable_deck.core.rulesoverview import build_rules_overview, format_rules_overview
from portable_deck.app.sessionstorage import save_session, load_session
from portable_deck.app.settingspresets import save_preset, load_preset
from portable_deck.cli import main


class RevealManyTests(unittest.TestCase):
    def game(self, **options):
        options.setdefault('allow_reveal_multiple_cards',True)
        return test_revealtotable.RevealToTableTests().game(**options)

    def test_order_public_entries_single_undo_checkpoint_and_no_hand_usage(self):
        g=self.game();before=copy.deepcopy(g.capture_undo_state())
        result=g.session.execute('reveal_many_to_table',count=3)
        self.assertTrue(result.success);self.assertEqual(result.value,('SECRET_0','SECRET_1','SECRET_2'))
        self.assertEqual([e['position'] for e in g.table_cards],[[0,0],[0,1],[0,2]])
        self.assertTrue(all(e['face_up'] for e in g.table_cards))
        self.assertTrue(all(not p.hand for p in g.players))
        self.assertEqual((g.cards_drawn_this_turn,g.cards_played_this_turn),(0,0))
        self.assertEqual(len(result.events),3);self.assertIn('SECRET_2',repr(result.messages))
        self.assertEqual(len(g.undo_stack),1);g.session.checkpoint_callback.assert_called_once()
        self.assertTrue(g.session.undo());self.assertEqual(g.capture_undo_state(),before)

    def test_source_and_table_capacity_checked_before_first_card(self):
        for options,count,code in [(dict(enable_table_limits=True,max_table_rows=1,max_table_columns=2),3,'table_full'),
                                    ({},13,'insufficient_cards')]:
            g=self.game(**options);before=copy.deepcopy(g.capture_undo_state())
            with patch.object(g.deck,'draw_card',wraps=g.deck.draw_card) as draw:
                self.assertEqual(g.session.execute('reveal_many_to_table',count=count).code,code)
                with self.assertRaises(ActionValidationError):reveal_many_to_table(g,count)
                draw.assert_not_called()
            self.assertEqual(g.capture_undo_state(),before);self.assertFalse(g.undo_stack)
        g=self.game(enable_table_limits=True,max_table_rows=1,max_table_columns=2)
        before=copy.deepcopy(g.capture_undo_state())
        self.assertEqual(reveal_capacity(g),2);self.assertEqual(g.capture_undo_state(),before)
        self.assertTrue(g.session.execute('reveal_many_to_table',count=2).success)
        self.assertEqual(reveal_capacity(g),0)

    def test_named_piles_layouts_and_invalid_counts(self):
        for layout in [dict(allow_positioned_play=True),dict(allow_play_in_front_of_players=True)]:
            g=self.game(**layout);g.draw_piles.add('reserve','Reserve',['A','B','C'])
            self.assertTrue(g.session.execute('reveal_many_to_table',count=3,draw_pile_id='reserve').success)
            self.assertEqual([e['card'] for e in g.table_cards],['A','B','C'])
            self.assertEqual(len({tuple(e['position']) for e in g.table_cards}),3)
            self.assertEqual(len(g.deck.flat_deck),12)
        g=self.game();before=copy.deepcopy(g.capture_undo_state())
        for count in [0,-1,True,'2',2.5,None]:
            self.assertEqual(g.session.execute('reveal_many_to_table',count=count).code,'invalid_count')
            self.assertEqual(g.capture_undo_state(),before)

    def test_permissions_turn_rules_and_failed_second_event_roll_back_batch(self):
        for options in [dict(allow_reveal_multiple_cards=False),dict(allow_reveal_to_table=False),dict(enable_table=False)]:
            self.assertEqual(self.game(**options).session.execute('reveal_many_to_table',count=2).code,'action_disabled')
        g=self.game(turn_draw_limit=0,enable_turn_play_limit=True,turn_play_limit=0,block_draw_after_play=True)
        self.assertTrue(g.session.execute('reveal_many_to_table',count=2).success)
        g=self.game();before=copy.deepcopy(g.capture_undo_state());original=g.log_action;calls=[]
        def fail_second(*args,**kwargs):
            calls.append(1)
            if len(calls)==2:raise ValueError('event failed')
            return original(*args,**kwargs)
        with patch.object(g,'log_action',side_effect=fail_second):
            self.assertFalse(g.session.execute('reveal_many_to_table',count=3).success)
        self.assertEqual(g.capture_undo_state(),before);self.assertFalse(g.undo_stack)

    def test_gui_prompt_caps_count_cancel_and_table_change(self):
        g=self.game(enable_table_limits=True,max_table_rows=1,max_table_columns=2);gui=HandoffGUI(g,enabled=False)
        with patch('tkinter.simpledialog.askinteger',return_value=2) as question:
            self.assertTrue(gui.reveal_multiple_cards().success)
        self.assertEqual(question.call_args.kwargs['maxvalue'],2)
        g=self.game();gui=HandoffGUI(g,enabled=False)
        before=copy.deepcopy(g.capture_undo_state())
        with patch('tkinter.simpledialog.askinteger',return_value=None):self.assertIsNone(gui.reveal_multiple_cards())
        self.assertEqual(g.capture_undo_state(),before)
        def change(*a,**kw):g.session.execute('reveal_to_table');return 2
        with patch('tkinter.simpledialog.askinteger',side_effect=change),patch(
            'portable_deck.ui.gameguiactions.messagebox.showwarning'):
            self.assertIsNone(gui.reveal_multiple_cards())
        self.assertEqual(len(g.table_cards),1)

    def test_save_legacy_restart_newdeal_presets_and_validation(self):
        g=self.game(allow_new_deal=True);g.session.execute('reveal_many_to_table',count=2)
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'save.json';save_session(g,path)
            loaded=load_session(Game,path);self.assertTrue(loaded.allow_reveal_multiple_cards)
            self.assertEqual(len(loaded.table_cards),2)
            self.assertTrue(loaded.session.undo());self.assertFalse(loaded.table_cards)
            self.assertTrue(loaded.restart().allow_reveal_multiple_cards)
            self.assertTrue(loaded.session.execute('new_deal').success);self.assertTrue(loaded.allow_reveal_multiple_cards)
            original=json.loads(path.read_text(encoding='utf-8'))
            data=copy.deepcopy(original);data.pop('allow_reveal_multiple_cards')
            path.write_text(json.dumps(data),encoding='utf-8')
            self.assertFalse(load_session(Game,path).allow_reveal_multiple_cards)
            for value in [1,'true',None]:
                with self.assertRaises(ValueError):self.game(allow_reveal_multiple_cards=value)
                with self.assertRaises(ValueError):validate_settings({'allow_reveal_multiple_cards':value})
                data=copy.deepcopy(original);data['allow_reveal_multiple_cards']=value
                path.write_text(json.dumps(data),encoding='utf-8')
                with self.assertRaises(ValueError):load_session(Game,path)
            preset=Path(folder)/'preset.json';settings=dict(num_players=3,enable_special_actions=True,
                allow_reveal_to_table=True,allow_reveal_multiple_cards=True)
            self.assertTrue(load_preset(preset,save_preset(preset,settings)).settings['allow_reveal_multiple_cards'])
        self.assertIn('Reveal multiple top draw cards onto the table',format_rules_overview(build_rules_overview(g)))

    def test_cli_headless_flag_and_reveal(self):
        args=['--players','2','--hand','0','--reveal-multiple-cards','--json']
        with patch('portable_deck.cli.run_cli',return_value=0) as run:main(args)
        self.assertTrue(run.call_args.args[0].allow_reveal_to_table)
        self.assertTrue(run.call_args.args[0].allow_reveal_multiple_cards)
        script=f"import sys;from portable_deck.cli import main;main({args!r});assert 'tkinter' not in sys.modules"
        result=subprocess.run([sys.executable,'-B','-c',script],input='reveal-many 3\nshow\nundo\nquit\n',
                              text=True,capture_output=True,timeout=30)
        self.assertEqual(result.returncode,0,result.stderr)
        lines=[json.loads(line) for line in result.stdout.splitlines()]
        self.assertTrue(any(line.get('action')=='reveal_many_to_table' and line['success'] for line in lines))
        status=next(line['view']['status'] for line in lines if line['type']=='view')
        self.assertEqual(status['table_count'],3)
