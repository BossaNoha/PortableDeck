import copy
import io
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
from portable_deck.core.actionavailability import action_availability
from portable_deck.core.settingsvalidation import validate_settings
from portable_deck.core.rulesoverview import build_rules_overview, format_rules_overview
from portable_deck.core.selectionsnapshot import build_selection_snapshot
from portable_deck.core.sessionstatus import build_session_status
from portable_deck.ui.dealtargetsui import DealTargetsUI
from portable_deck.app.sessionstorage import save_session, load_session
from portable_deck.app.settingspresets import save_preset, load_preset
from portable_deck.cli import main


class IndividualDealTargetsTests(unittest.TestCase):
    def game(self, **options):
        options.setdefault('allow_individual_deal_targets',True)
        return test_dealtohandsize.DealToHandSizeTests().game(**options)

    def test_common_fallback_zero_larger_targets_round_robin_and_undo(self):
        g=self.game();before=copy.deepcopy(g.capture_undo_state())
        result=g.session.execute('deal_to_hand_size',target_size=2,player_targets=[3,0,None])
        self.assertTrue(result.success);self.assertEqual(result.value,4)
        self.assertEqual(g.players[0].hand,['OLD0','SECRET_0','SECRET_2'])
        self.assertEqual(len(g.players[1].hand),3)
        self.assertEqual(g.players[2].hand,['SECRET_1','SECRET_3'])
        self.assertNotIn('SECRET',repr(result.events)+repr(result.messages))
        self.assertEqual(result.events[-1]['player_targets'],(('Player1',3),('Player2',0),('Player3',2)))
        self.assertEqual(len(g.undo_stack),1);g.session.checkpoint_callback.assert_called_once()
        self.assertTrue(g.session.undo());self.assertEqual(g.capture_undo_state(),before)

    def test_custom_distribution_possible_when_no_common_target_is_feasible(self):
        g=self.game();g.players[0].hand=[];g.deck.flat_deck[:]=['ONE']
        self.assertTrue(action_availability(g,'deal_to_hand_size').allowed)
        self.assertTrue(g.session.execute('deal_to_hand_size',target_size=0,player_targets=[1,None,None]).success)
        self.assertEqual([len(p.hand) for p in g.players],[1,3,0])

    def test_insufficient_capacity_and_invalid_overrides_reject_entire_request(self):
        g=self.game();before=copy.deepcopy(g.capture_undo_state())
        for targets in [[0,0,20],[-1,None,None],[True,None,None],['2',None,None],[2.5,None,None],
                        [1,None],{},'3']:
            with self.subTest(targets=targets):
                self.assertFalse(g.session.execute('deal_to_hand_size',target_size=2,player_targets=targets).success)
                self.assertEqual(g.capture_undo_state(),before)
        self.assertFalse(g.undo_stack);g.session.checkpoint_callback.assert_not_called()
        self.assertEqual(g.session.execute('deal_to_hand_size',target_size=0,player_targets=[0,0,0]).code,'hand_target_reached')
        self.assertEqual(g.capture_undo_state(),before)

    def test_switch_and_departed_player_target_and_reverse(self):
        g=self.game(allow_individual_deal_targets=False)
        self.assertEqual(g.session.execute('deal_to_hand_size',target_size=2,player_targets=[0,None,None]).code,'action_disabled')
        self.assertTrue(g.session.execute('deal_to_hand_size',target_size=2).success)
        g=self.game();g.left_players=[2]
        self.assertTrue(g.session.execute('deal_to_hand_size',target_size=2,player_targets=[3,0,100]).success)
        self.assertEqual(g.players[2].hand,[])
        g=self.game();g.turn_direction=-1;g.players[1].hand=[]
        self.assertTrue(g.session.execute('deal_to_hand_size',target_size=0,player_targets=[2,1,2]).success)
        self.assertEqual(g.players[0].hand,['OLD0','SECRET_0'])
        self.assertEqual(g.players[2].hand,['SECRET_1','SECRET_3'])
        self.assertEqual(g.players[1].hand,['SECRET_2'])

    def dialog(self,g):
        gui=HandoffGUI(g,enabled=False)
        dialog=DealTargetsUI(gui);dialog.window=Mock()
        dialog.parameters={};dialog.snapshot=build_selection_snapshot(g);dialog.status=build_session_status(g)
        dialog.common=SimpleNamespace(get=lambda:'2')
        dialog.targets={0:SimpleNamespace(get=lambda:'3'),1:SimpleNamespace(get=lambda:'0'),2:SimpleNamespace(get=lambda:'')}
        return dialog

    def test_gui_submit_one_action_and_changed_hands_refuse(self):
        g=self.game();dialog=self.dialog(g)
        self.assertTrue(dialog.submit().success)
        self.assertEqual([len(p.hand) for p in g.players],[3,3,2])
        g=self.game();dialog=self.dialog(g);g.players[2].hand.append('CHANGED')
        before=copy.deepcopy(g.capture_undo_state())
        with patch('portable_deck.ui.dealtargetsui.messagebox.showwarning') as warning:
            self.assertIsNone(dialog.submit());warning.assert_called_once()
        self.assertEqual(g.capture_undo_state(),before)
        g=self.game();dialog=self.dialog(g);dialog.targets[0]=SimpleNamespace(get=lambda:'bad')
        with patch('portable_deck.ui.dealtargetsui.messagebox.showwarning'):
            self.assertIsNone(dialog.submit())
        self.assertFalse(g.undo_stack)

    def test_save_legacy_restart_newdeal_presets_and_flag_validation(self):
        g=self.game(allow_new_deal=True);g.session.execute('deal_to_hand_size',target_size=2,player_targets=[3,0,None])
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'save.json';save_session(g,path)
            loaded=load_session(Game,path);self.assertTrue(loaded.allow_individual_deal_targets)
            self.assertTrue(loaded.session.undo());self.assertEqual(len(loaded.players[0].hand),1)
            self.assertTrue(loaded.restart().allow_individual_deal_targets)
            self.assertTrue(loaded.session.execute('new_deal').success);self.assertTrue(loaded.allow_individual_deal_targets)
            original=json.loads(path.read_text(encoding='utf-8'))
            data=copy.deepcopy(original);data.pop('allow_individual_deal_targets')
            path.write_text(json.dumps(data),encoding='utf-8')
            self.assertFalse(load_session(Game,path).allow_individual_deal_targets)
            for value in [1,'true',None]:
                with self.assertRaises(ValueError):self.game(allow_individual_deal_targets=value)
                with self.assertRaises(ValueError):validate_settings({'allow_individual_deal_targets':value})
                data=copy.deepcopy(original);data['allow_individual_deal_targets']=value
                path.write_text(json.dumps(data),encoding='utf-8')
                with self.assertRaises(ValueError):load_session(Game,path)
            preset=Path(folder)/'preset.json';settings=dict(num_players=3,enable_special_actions=True,
                allow_deal_to_hand_size=True,allow_individual_deal_targets=True)
            self.assertTrue(load_preset(preset,save_preset(preset,settings)).settings['allow_individual_deal_targets'])
        self.assertIn('Individual targets when filling active hands',format_rules_overview(build_rules_overview(g)))

    def test_cli_overrides_headless_and_invalid_pairs(self):
        args=['--players','3','--hand','0','--individual-deal-targets','--json']
        with patch('portable_deck.cli.run_cli',return_value=0) as run:main(args)
        self.assertTrue(run.call_args.args[0].allow_individual_deal_targets)
        self.assertTrue(run.call_args.args[0].allow_deal_to_hand_size)
        script=f"import sys;from portable_deck.cli import main;main({args!r});assert 'tkinter' not in sys.modules"
        result=subprocess.run([sys.executable,'-B','-c',script],
            input='deal-to 2 1 3 2 0\nshow\ndeal-to 2 1\ndeal-to 2 1 3 1 4\ndeal-to 2 4 2\nquit\n',
            text=True,capture_output=True,timeout=30)
        self.assertEqual(result.returncode,0,result.stderr)
        lines=[json.loads(line) for line in result.stdout.splitlines()]
        status=next(line['view']['status'] for line in lines if line['type']=='view')
        self.assertEqual([p['card_count'] for p in status['players']],[3,0,2])
        self.assertEqual(sum(line.get('type')=='error' for line in lines),3)
