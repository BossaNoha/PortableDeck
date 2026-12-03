import copy
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tests.turns import test_turndrawlimit
from portable_deck.core.game import Game
from portable_deck.core.actionerrors import ActionValidationError
from portable_deck.core.actionavailability import drop_availability
from portable_deck.core.sessionstatus import build_session_status
from portable_deck.core.settingsvalidation import validate_settings
from portable_deck.core.rulesoverview import build_rules_overview, format_rules_overview
from portable_deck.app.sessionstorage import save_session, load_session
from portable_deck.app.settingspresets import save_preset, load_preset
from portable_deck.cli import main


class TurnPlayLimitTests(unittest.TestCase):
    def game(self, **options):
        defaults=dict(enable_turn_play_limit=True,turn_play_limit=2,allow_play_multiple_cards=True)
        defaults.update(options)
        g=test_turndrawlimit.TurnDrawLimitTests().game(**defaults)
        g.players[0].hand[:]=['SECRET_A','SECRET_B','SECRET_C','SECRET_D']
        return g

    def test_normal_positioned_face_down_personal_and_swap_share_one_budget(self):
        g=self.game(enable_personal_piles=True)
        self.assertTrue(g.session.execute('play_personal_pile',card_index=0,owner=0,pile_index=0).success)
        self.assertTrue(g.session.execute('play_card',card_index=0).success)
        before=copy.deepcopy(g.capture_undo_state())
        self.assertEqual(g.session.execute('play_personal_pile',card_index=0,owner=0,pile_index=0).code,'play_limit_exceeded')
        self.assertEqual(g.session.execute('play_card',card_index=0).code,'play_limit_exceeded')
        self.assertEqual(g.capture_undo_state(),before)
        g=self.game(allow_positioned_play=True,occupied_slot_action='swap',enable_flipping=True,
                    allow_face_down_table_cards=True)
        self.assertTrue(g.session.execute('play_at_position',card_index=0,target_position=(0,0)).success)
        self.assertTrue(g.session.execute('swap_table_card',card_index=0,table_index=0).success)
        self.assertEqual(g.cards_played_this_turn,2)
        self.assertEqual(g.session.execute('play_face_down',card_index=0,target_position=(0,1)).code,'play_limit_exceeded')
        g=self.game(turn_play_limit=1,enable_flipping=True,allow_face_down_table_cards=True)
        result=g.session.execute('play_face_down',card_index=0)
        self.assertTrue(result.success);self.assertEqual(g.cards_played_this_turn,1)
        self.assertNotIn('SECRET',repr(result.events)+repr(result.messages))

    def test_batch_refuses_before_first_card_and_success_is_one_undo(self):
        g=self.game();before=copy.deepcopy(g.capture_undo_state())
        with patch.object(g,'play_to_table',wraps=g.play_to_table) as play:
            self.assertEqual(g.session.execute('play_cards',card_indices=[0,1,2]).code,'play_limit_exceeded')
            play.assert_not_called()
        self.assertEqual(g.capture_undo_state(),before)
        self.assertFalse(g.undo_stack);g.session.checkpoint_callback.assert_not_called()
        self.assertTrue(g.session.execute('play_cards',card_indices=[0,1]).success)
        self.assertEqual(g.cards_played_this_turn,2);self.assertEqual(len(g.undo_stack),1)
        self.assertTrue(g.session.undo());self.assertEqual(g.capture_undo_state(),before)

    def test_direct_model_checks_and_invalid_plays_do_not_spend_budget(self):
        g=self.game(turn_play_limit=0,enable_personal_piles=True,allow_positioned_play=True,occupied_slot_action='swap')
        g.table_cards[:]=[dict(card='TABLE',player='P',position=[0,0],face_up=True)]
        before=copy.deepcopy(g.capture_undo_state())
        for action in [lambda:g.play_to_table(1,(0,1)),lambda:g.play_to_personal_pile(1,0,0),lambda:g.swap_with_table(1,0)]:
            with self.assertRaises(ActionValidationError):action()
            self.assertEqual(g.capture_undo_state(),before)
        g=self.game(allow_positioned_play=True)
        self.assertFalse(g.session.execute('play_at_position',card_index=0,target_position=(99,99)).success)
        self.assertFalse(g.session.execute('play_card',card_index=99).success)
        self.assertEqual(g.cards_played_this_turn,0)
        with patch.object(g,'log_action',side_effect=ValueError('event failed')):
            self.assertFalse(g.session.execute('play_card',card_index=0).success)
        self.assertEqual(g.cards_played_this_turn,0)

    def test_drag_drop_refuses_at_limit_and_undo_restores_availability(self):
        g=self.game(turn_play_limit=1)
        proposal=drop_availability(g,'hand',0,(100,100))
        self.assertTrue(proposal.availability.allowed)
        self.assertTrue(g.session.execute(proposal.action,card_index=0,target_position=proposal.target_position).success)
        self.assertEqual(drop_availability(g,'hand',0).availability.code,'play_limit_exceeded')
        self.assertTrue(g.session.undo())
        self.assertTrue(drop_availability(g,'hand',0).availability.allowed)

    def test_discard_transfers_and_table_moves_do_not_count_but_fallback_play_does(self):
        g=self.game(turn_play_limit=0)
        self.assertTrue(g.session.execute('discard_card',card_index=0).success)
        self.assertTrue(g.session.execute('draw_card').success)
        self.assertEqual(g.cards_played_this_turn,0)
        g=self.game(enable_table=False,enable_discard_pile=False,enable_interactions=False,turn_play_limit=1)
        self.assertTrue(g.session.execute('play_card',card_index=0).success)
        self.assertEqual(g.cards_played_this_turn,1)
        self.assertEqual(g.session.execute('play_card',card_index=0).code,'play_limit_exceeded')
        with self.assertRaises(ActionValidationError):g.play_back_to_draw_pile(1)

    def test_turn_end_modes_reset_reverse_preserves_and_failed_end_retains(self):
        for parameters in [{},dict(next_player=0),dict(next_player=2),dict(skip_next=True)]:
            g=self.game();g.session.execute('play_card',card_index=0)
            self.assertTrue(g.session.execute('reverse_turn_order').success)
            self.assertEqual(g.cards_played_this_turn,1)
            before=copy.deepcopy(g.capture_undo_state())
            self.assertTrue(g.session.execute('end_turn',**parameters).success)
            self.assertEqual(g.cards_played_this_turn,0)
            self.assertTrue(g.session.undo());self.assertEqual(g.capture_undo_state(),before)
        g=self.game(enable_end_turn_hand_limit=True,end_turn_hand_limit=0)
        g.session.execute('play_card',card_index=0)
        self.assertFalse(g.session.execute('end_turn').success)
        self.assertEqual(g.cards_played_this_turn,1)
        g=self.game(allow_new_deal=True);g.session.execute('play_card',card_index=0)
        self.assertTrue(g.session.execute('new_deal').success);self.assertEqual(g.cards_played_this_turn,0)
        self.assertTrue(g.session.undo());self.assertEqual(g.cards_played_this_turn,1)

    def test_disabled_rule_and_status_rules(self):
        g=self.game(enable_turn_play_limit=False,turn_play_limit=0)
        self.assertTrue(g.session.execute('play_cards',card_indices=[0,1,2]).success)
        self.assertIsNone(build_session_status(g).turn_play_limit)
        g=self.game();g.session.execute('play_card',card_index=0)
        status=build_session_status(g)
        self.assertEqual((status.turn_play_limit,status.cards_played_this_turn,status.turn_play_remaining),(2,1,1))
        self.assertIn('Maximum cards played per turn: 2',format_rules_overview(build_rules_overview(g)))

    def test_save_legacy_restart_presets_and_invalid_data(self):
        g=self.game();g.session.execute('play_card',card_index=0)
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'save.json';save_session(g,path)
            loaded=load_session(Game,path)
            self.assertEqual(build_session_status(loaded).turn_play_remaining,1)
            self.assertTrue(loaded.session.undo());self.assertEqual(loaded.cards_played_this_turn,0)
            restarted=loaded.restart();self.assertTrue(restarted.enable_turn_play_limit)
            self.assertEqual(restarted.cards_played_this_turn,0)
            original=json.loads(path.read_text(encoding='utf-8'))
            data=copy.deepcopy(original)
            for key in ['enable_turn_play_limit','turn_play_limit','cards_played_this_turn']:data.pop(key)
            path.write_text(json.dumps(data),encoding='utf-8')
            legacy=load_session(Game,path)
            self.assertFalse(legacy.enable_turn_play_limit);self.assertEqual(legacy.cards_played_this_turn,0)
            for value in [-1,True,'2',1.5]:
                with self.assertRaises(ValueError):self.game(turn_play_limit=value)
                with self.assertRaises(ValueError):validate_settings({'turn_play_limit':value})
                data=copy.deepcopy(original);data['cards_played_this_turn']=value
                path.write_text(json.dumps(data),encoding='utf-8')
                with self.assertRaises(ValueError):load_session(Game,path)
            preset=Path(folder)/'preset.json';settings=dict(num_players=3,enable_turn_play_limit=True,turn_play_limit=0)
            self.assertEqual(load_preset(preset,save_preset(preset,settings)).settings['turn_play_limit'],0)
        for enabled in [1,'true',None]:
            with self.assertRaises(ValueError):self.game(enable_turn_play_limit=enabled)

    def test_cli_headless_flag_and_budget(self):
        args=['--players','2','--hand','3','--turn-play-limit','1','--json']
        with patch('portable_deck.cli.run_cli',return_value=0) as run:main(args)
        self.assertTrue(run.call_args.args[0].enable_turn_play_limit)
        script=f"import sys;from portable_deck.cli import main;main({args!r});assert 'tkinter' not in sys.modules"
        result=subprocess.run([sys.executable,'-B','-c',script],input='play 1\nplay 1\nshow\nend\nplay 1\nquit\n',
                              text=True,capture_output=True,timeout=30)
        self.assertEqual(result.returncode,0,result.stderr)
        lines=[json.loads(line) for line in result.stdout.splitlines()]
        self.assertEqual(sum(line.get('code')=='play_limit_exceeded' for line in lines),1)
        status=next(line['view']['status'] for line in lines if line['type']=='view')
        self.assertEqual((status['cards_played_this_turn'],status['turn_play_remaining']),(1,0))
        with patch('sys.stderr',new_callable=io.StringIO):
            with self.assertRaises(SystemExit):main(['--turn-play-limit','-1'])
