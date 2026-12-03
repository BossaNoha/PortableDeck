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
from portable_deck.core.drawpersonal import deal_draw_to_personal_pile, draw_personal_targets
from portable_deck.core.actionerrors import ActionValidationError
from portable_deck.core.selectionsnapshot import build_selection_snapshot
from portable_deck.core.settingsvalidation import validate_settings
from portable_deck.core.rulesoverview import build_rules_overview, format_rules_overview
from portable_deck.ui.drawpersonalui import DrawPersonalUI
from portable_deck.app.sessionstorage import save_session, load_session
from portable_deck.app.settingspresets import save_preset, load_preset
from portable_deck.cli import main


class DrawPersonalTests(unittest.TestCase):
    def game(self, **options):
        defaults=dict(allow_deal_draw_to_personal_pile=True,enable_personal_piles=True)
        defaults.update(options)
        return test_turndrawlimit.TurnDrawLimitTests().game(**defaults)

    def test_direct_public_distribution_one_undo_no_hand_or_turn_usage(self):
        g=self.game();g.personal_piles[0][0][:]=['OLD'];before=copy.deepcopy(g.capture_undo_state())
        result=g.session.execute('deal_draw_to_personal_pile',count=3,owner=0,pile_index=0)
        self.assertTrue(result.success);self.assertEqual(result.value,3)
        self.assertEqual(g.personal_piles[0][0],['OLD','SECRET_0','SECRET_1','SECRET_2'])
        self.assertFalse(any(p.hand for p in g.players))
        self.assertEqual((g.cards_drawn_this_turn,g.cards_played_this_turn),(0,0))
        self.assertIn('SECRET_2',repr(result.events)+repr(result.messages))
        self.assertEqual(len(g.undo_stack),1);g.session.checkpoint_callback.assert_called_once()
        self.assertTrue(g.session.undo());self.assertEqual(g.capture_undo_state(),before)

    def test_bottom_time_and_size_order_match_normal_insertion(self):
        cases=[(dict(ordered=True,order_by='time',new_card='bottom'),['3 of Test','1 of Test','2 of Test']),
               (dict(ordered=True,order_by='size',size_order='up'),['1 of Test','2 of Test','3 of Test']),
               (dict(ordered=True,order_by='size',size_order='down'),['3 of Test','2 of Test','1 of Test'])]
        for rule,expected in cases:
            g=self.game(personal_pile_settings=[[rule]])
            g.deck.flat_deck[:]=['1 of Test','3 of Test'];g.personal_piles[0][0][:]=['2 of Test']
            self.assertTrue(g.session.execute('deal_draw_to_personal_pile',count=2,owner=0,pile_index=0).success)
            self.assertEqual(g.personal_piles[0][0],expected)

    def test_access_other_player_departed_and_named_source(self):
        g=self.game(personal_pile_settings=[[{}],[{'access':'everyone'}]])
        g.draw_piles.add('mine','Mine',['A','B'],owner=0)
        self.assertTrue(g.session.execute('deal_draw_to_personal_pile',count=2,owner=1,pile_index=0,draw_pile_id='mine').success)
        self.assertEqual(g.personal_piles[1][0],['A','B']);self.assertEqual(len(g.deck.flat_deck),12)
        g=self.game();before=copy.deepcopy(g.capture_undo_state())
        self.assertEqual(g.session.execute('deal_draw_to_personal_pile',count=1,owner=1,pile_index=0).code,'access_denied')
        self.assertEqual(g.capture_undo_state(),before)
        g.left_players=[1]
        self.assertEqual(g.session.execute('deal_draw_to_personal_pile',count=1,owner=1,pile_index=0).code,'target_left')
        self.assertTrue(all(p.owner!=1 for p in draw_personal_targets(g)))

    def test_invalid_piles_counts_and_capacity_are_atomic(self):
        g=self.game();before=copy.deepcopy(g.capture_undo_state())
        with patch.object(g.deck,'draw_card',wraps=g.deck.draw_card) as draw:
            self.assertEqual(g.session.execute('deal_draw_to_personal_pile',count=13,owner=0,pile_index=0).code,'insufficient_cards')
            with self.assertRaises(ActionValidationError):deal_draw_to_personal_pile(g,13,0,0)
            for owner,pile in [(True,0),(0,False),(-1,0),(0,99),(99,0),('0',0)]:
                self.assertEqual(g.session.execute('deal_draw_to_personal_pile',count=1,owner=owner,pile_index=pile).code,'invalid_pile')
            draw.assert_not_called()
        for count in [0,-1,True,'2',2.5,None]:
            self.assertEqual(g.session.execute('deal_draw_to_personal_pile',count=count,owner=0,pile_index=0).code,'invalid_count')
        self.assertEqual(g.capture_undo_state(),before);self.assertFalse(g.undo_stack)

    def test_flags_individual_limits_no_refill_and_failure_rollback(self):
        for options in [dict(allow_deal_draw_to_personal_pile=False),dict(enable_table=False),dict(enable_personal_piles=False),dict(enable_special_actions=False)]:
            self.assertEqual(self.game(**options).session.execute('deal_draw_to_personal_pile',count=1,owner=0,pile_index=0).code,'action_disabled')
        g=self.game(turn_draw_limit=0,enable_turn_play_limit=True,turn_play_limit=0,block_draw_after_play=True)
        self.assertTrue(g.session.execute('deal_draw_to_personal_pile',count=2,owner=0,pile_index=0).success)
        g=self.game();before=copy.deepcopy(g.capture_undo_state());original=g.log_action;calls=[]
        def fail(*args,**kwargs):
            calls.append(1)
            if len(calls)==2:raise ValueError('event failed')
            return original(*args,**kwargs)
        with patch.object(g,'log_action',side_effect=fail):
            self.assertFalse(g.session.execute('deal_draw_to_personal_pile',count=3,owner=0,pile_index=0).success)
        self.assertEqual(g.capture_undo_state(),before)

    def test_empty_source_does_not_automatically_recycle(self):
        g=self.game(enable_linked_recycling=True,allow_recycle_discard_to_deck=True,
                    draw_pile_recycling={'main':dict(personal=False,pile_index=0,automatic=True)})
        g.deck.flat_deck.clear();g.discard_pile[:]=['RECYCLE']
        before=copy.deepcopy(g.capture_undo_state())
        self.assertEqual(g.session.execute('deal_draw_to_personal_pile',count=1,owner=0,pile_index=0).code,'empty_deck')
        self.assertEqual(g.capture_undo_state(),before)

    def test_gui_target_and_changed_access(self):
        g=self.game();dialog=DrawPersonalUI(HandoffGUI(g,enabled=False));dialog.window=Mock()
        dialog.parameters={};dialog.snapshot=build_selection_snapshot(g);dialog.destinations=draw_personal_targets(g)
        dialog.count=SimpleNamespace(get=lambda:'2');dialog.destination=SimpleNamespace(current=lambda:0)
        self.assertTrue(dialog.submit().success);self.assertEqual(g.personal_piles[0][0],['SECRET_0','SECRET_1'])
        g=self.game();dialog=DrawPersonalUI(HandoffGUI(g,enabled=False));dialog.window=Mock()
        dialog.parameters={};dialog.snapshot=build_selection_snapshot(g);dialog.destinations=draw_personal_targets(g)
        dialog.count=SimpleNamespace(get=lambda:'2');dialog.destination=SimpleNamespace(current=lambda:0)
        g.personal_pile_settings[0][0]['access']='everyone_but_owner'
        before=copy.deepcopy(g.capture_undo_state())
        with patch('portable_deck.ui.drawpersonalui.messagebox.showwarning'):
            self.assertIsNone(dialog.submit())
        self.assertEqual(g.capture_undo_state(),before)

    def test_save_legacy_restart_newdeal_presets_and_validation(self):
        g=self.game(allow_new_deal=True);g.session.execute('deal_draw_to_personal_pile',count=2,owner=0,pile_index=0)
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'save.json';save_session(g,path)
            loaded=load_session(Game,path);self.assertTrue(loaded.allow_deal_draw_to_personal_pile)
            self.assertEqual(loaded.personal_piles[0][0],['SECRET_0','SECRET_1'])
            self.assertTrue(loaded.session.undo());self.assertFalse(loaded.personal_piles[0][0])
            self.assertTrue(loaded.restart().allow_deal_draw_to_personal_pile)
            self.assertTrue(loaded.session.execute('new_deal').success);self.assertTrue(loaded.allow_deal_draw_to_personal_pile)
            original=json.loads(path.read_text(encoding='utf-8'))
            data=copy.deepcopy(original);data.pop('allow_deal_draw_to_personal_pile')
            path.write_text(json.dumps(data),encoding='utf-8')
            self.assertFalse(load_session(Game,path).allow_deal_draw_to_personal_pile)
            for value in [1,'true',None]:
                with self.assertRaises(ValueError):self.game(allow_deal_draw_to_personal_pile=value)
                with self.assertRaises(ValueError):validate_settings({'allow_deal_draw_to_personal_pile':value})
                data=copy.deepcopy(original);data['allow_deal_draw_to_personal_pile']=value
                path.write_text(json.dumps(data),encoding='utf-8')
                with self.assertRaises(ValueError):load_session(Game,path)
            preset=Path(folder)/'preset.json';settings=dict(num_players=3,enable_special_actions=True,allow_deal_draw_to_personal_pile=True)
            self.assertTrue(load_preset(preset,save_preset(preset,settings)).settings['allow_deal_draw_to_personal_pile'])
        self.assertIn('Deal top draw cards directly to a personal pile',format_rules_overview(build_rules_overview(g)))

    def test_cli_headless_flag_and_command(self):
        args=['--players','2','--hand','0','--deal-draw-to-personal-pile','--json']
        with patch('portable_deck.cli.run_cli',return_value=0) as run:main(args)
        self.assertTrue(run.call_args.args[0].allow_deal_draw_to_personal_pile)
        self.assertTrue(run.call_args.args[0].enable_personal_piles)
        script=f"import sys;from portable_deck.cli import main;main({args!r});assert 'tkinter' not in sys.modules"
        result=subprocess.run([sys.executable,'-B','-c',script],input='deal-pile 2 1 1\nshow\nundo\nquit\n',
                              text=True,capture_output=True,timeout=30)
        self.assertEqual(result.returncode,0,result.stderr)
        lines=[json.loads(line) for line in result.stdout.splitlines()]
        self.assertTrue(any(line.get('action')=='deal_draw_to_personal_pile' and line['success'] for line in lines))
        status=next(line['view']['status'] for line in lines if line['type']=='view')
        self.assertEqual([p['card_count'] for p in status['players']],[0,0])
        self.assertEqual(status['table_count'],2)
