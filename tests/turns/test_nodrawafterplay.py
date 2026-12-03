import copy
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tests.turns import test_turnplaylimit
from portable_deck.core.game import Game
from portable_deck.core.actionerrors import ActionValidationError
from portable_deck.core.actionavailability import action_availability
from portable_deck.core.sessionstatus import build_session_status
from portable_deck.core.settingsvalidation import validate_settings
from portable_deck.core.turndrawminimum import draw_minimum_waived
from portable_deck.core.rulesoverview import build_rules_overview, format_rules_overview
from portable_deck.app.sessionstorage import save_session, load_session
from portable_deck.app.settingspresets import save_preset, load_preset
from portable_deck.cli import main


class NoDrawAfterPlayTests(unittest.TestCase):
    def game(self, **options):
        defaults=dict(block_draw_after_play=True,allow_draw_from_discard=True,allow_draw_to_hand_size=True)
        defaults.update(options)
        return test_turnplaylimit.TurnPlayLimitTests().game(**defaults)

    def test_all_draw_actions_and_direct_paths_refuse_without_mutation(self):
        g=self.game();g.draw_piles.add('reserve','Reserve',['PRIVATE_A','PRIVATE_B'])
        g.discard_pile[:]=['DISCARD']
        self.assertTrue(g.session.execute('play_card',card_index=0).success)
        preview=g.session.execute('search_draw_pile',draw_pile_id='reserve').value
        before=copy.deepcopy(g.capture_undo_state());stack=copy.deepcopy(g.undo_stack)
        actions=[('draw_card',{}),('draw_card',dict(draw_pile_id='reserve')),('draw_cards',dict(count=2)),
                 ('draw_to_hand_size',dict(target_size=5)),('draw_from_discard',dict(source_index=0)),
                 ('take_searched_card',dict(preview_token=preview.token,card_index=0,draw_pile_id='reserve'))]
        for action,parameters in actions:
            with self.subTest(action=action):
                self.assertEqual(g.session.execute(action,**parameters).code,'draw_after_play_blocked')
                self.assertEqual(g.capture_undo_state(),before);self.assertEqual(g.undo_stack,stack)
        for operation in [lambda:g.deal_card_to_current(),lambda:g.draw_cards(1),
                          lambda:g.draw_to_hand_size(5),lambda:g.session.draw_from_discard({'source_index':0})]:
            with self.assertRaises(ActionValidationError):operation()
            self.assertEqual(g.capture_undo_state(),before)
        self.assertTrue(g.session.execute('peek_draw_pile',count=1).success)
        self.assertTrue(build_session_status(g).draw_closed_after_play)

    def test_draw_before_play_and_disabled_rule(self):
        g=self.game(enable_turn_play_limit=False)
        self.assertTrue(g.session.execute('draw_card').success)
        self.assertFalse(build_session_status(g).draw_closed_after_play)
        self.assertTrue(g.session.execute('play_card',card_index=0).success)
        self.assertEqual(g.session.execute('draw_card').code,'draw_after_play_blocked')
        g=self.game(block_draw_after_play=False)
        self.assertTrue(g.session.execute('play_card',card_index=0).success)
        self.assertTrue(g.session.execute('draw_card').success)

    def test_all_counted_play_paths_close_drawing_but_discard_does_not(self):
        cases=[('play_card',dict(card_index=0),{}),
               ('play_cards',dict(card_indices=[0,1]),{}),
               ('play_at_position',dict(card_index=0,target_position=(0,0)),dict(allow_positioned_play=True)),
               ('play_face_down',dict(card_index=0),dict(enable_flipping=True,allow_face_down_table_cards=True)),
               ('play_personal_pile',dict(card_index=0,owner=0,pile_index=0),dict(enable_personal_piles=True)),
               ('play_card',dict(card_index=0),dict(enable_table=False,enable_discard_pile=False,enable_interactions=False))]
        for action,parameters,options in cases:
            with self.subTest(action=action):
                g=self.game(**options)
                self.assertTrue(g.session.execute(action,**parameters).success)
                self.assertEqual(g.session.execute('draw_card').code,'draw_after_play_blocked')
        g=self.game();self.assertTrue(g.session.execute('discard_card',card_index=0).success)
        self.assertTrue(g.session.execute('draw_card').success)

    def test_pending_minimum_requires_draw_before_closing_and_waiver_does_not_deadlock(self):
        g=self.game(enable_turn_draw_minimum=True,turn_draw_minimum=2)
        self.assertEqual(g.session.execute('play_card',card_index=0).code,'draw_before_play_required')
        g.session.execute('draw_cards',count=2)
        self.assertTrue(g.session.execute('play_card',card_index=0).success)
        self.assertTrue(g.session.execute('end_turn').success)
        g=self.game(enable_turn_draw_minimum=True,turn_draw_minimum=2,waive_draw_minimum_when_empty=True)
        g.deck.flat_deck.clear()
        self.assertTrue(g.session.execute('play_card',card_index=0).success)
        g.deck.flat_deck[:]=['RETURNED']
        self.assertTrue(draw_minimum_waived(g))
        self.assertEqual(g.session.execute('draw_card').code,'draw_after_play_blocked')
        self.assertTrue(g.session.execute('end_turn').success)
        g=self.game(enable_turn_draw_minimum=True,turn_draw_minimum=2,
                    enable_individual_draw_minimums=True,individual_draw_minimums=[0,None,None])
        self.assertTrue(g.session.execute('play_card',card_index=0).success)

    def test_undo_turn_modes_and_newdeal_reset_closed_state(self):
        for parameters in [{},dict(next_player=0),dict(next_player=2),dict(skip_next=True)]:
            g=self.game();g.session.execute('play_card',card_index=0)
            self.assertTrue(g.session.execute('reverse_turn_order').success)
            self.assertTrue(build_session_status(g).draw_closed_after_play)
            before=copy.deepcopy(g.capture_undo_state())
            self.assertTrue(g.session.execute('end_turn',**parameters).success)
            self.assertFalse(build_session_status(g).draw_closed_after_play)
            self.assertTrue(g.session.undo());self.assertEqual(g.capture_undo_state(),before)
        g=self.game();g.session.execute('play_card',card_index=0)
        self.assertTrue(g.session.undo());self.assertTrue(g.session.execute('draw_card').success)
        g=self.game(allow_new_deal=True);g.session.execute('play_card',card_index=0)
        self.assertTrue(g.session.execute('new_deal').success)
        self.assertFalse(build_session_status(g).draw_closed_after_play)
        self.assertTrue(g.session.undo());self.assertTrue(build_session_status(g).draw_closed_after_play)

    def test_failed_play_and_turn_end_keep_current_phase(self):
        g=self.game()
        self.assertFalse(g.session.execute('play_card',card_index=99).success)
        self.assertTrue(g.session.execute('draw_card').success)
        with patch.object(g,'log_action',side_effect=ValueError('event failed')):
            self.assertFalse(g.session.execute('play_card',card_index=0).success)
        self.assertFalse(build_session_status(g).draw_closed_after_play)
        g=self.game(enable_end_turn_hand_limit=True,end_turn_hand_limit=0)
        g.session.execute('play_card',card_index=0)
        self.assertFalse(g.session.execute('end_turn').success)
        self.assertTrue(build_session_status(g).draw_closed_after_play)

    def test_automatic_recycling_does_not_run_on_refused_draw(self):
        g=self.game(enable_linked_recycling=True,allow_recycle_discard_to_deck=True,
                    draw_pile_recycling={'main':dict(personal=False,pile_index=0,automatic=True)})
        g.deck.flat_deck.clear();g.discard_pile[:]=['RECYCLE']
        g.session.execute('play_card',card_index=0)
        before=copy.deepcopy(g.capture_undo_state())
        with patch.object(g,'recycle_discard_into_deck',side_effect=AssertionError('must not recycle')):
            self.assertEqual(g.session.execute('draw_card').code,'draw_after_play_blocked')
            with self.assertRaises(ActionValidationError):g.deal_card_to_current()
        self.assertEqual(g.capture_undo_state(),before)

    def test_save_legacy_restart_presets_validation_and_rules(self):
        g=self.game();g.session.execute('play_card',card_index=0)
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'save.json';save_session(g,path)
            loaded=load_session(Game,path)
            self.assertEqual(loaded.session.execute('draw_card').code,'draw_after_play_blocked')
            self.assertTrue(loaded.session.undo());self.assertTrue(loaded.session.execute('draw_card').success)
            restarted=loaded.restart();self.assertTrue(restarted.block_draw_after_play)
            self.assertFalse(build_session_status(restarted).draw_closed_after_play)
            original=json.loads(path.read_text(encoding='utf-8'))
            data=copy.deepcopy(original);data.pop('block_draw_after_play')
            path.write_text(json.dumps(data),encoding='utf-8')
            self.assertFalse(load_session(Game,path).block_draw_after_play)
            for value in [1,'true',None]:
                with self.assertRaises(ValueError):self.game(block_draw_after_play=value)
                with self.assertRaises(ValueError):validate_settings({'block_draw_after_play':value})
                data=copy.deepcopy(original);data['block_draw_after_play']=value
                path.write_text(json.dumps(data),encoding='utf-8')
                with self.assertRaises(ValueError):load_session(Game,path)
            preset=Path(folder)/'preset.json';settings=dict(num_players=3,block_draw_after_play=True)
            self.assertTrue(load_preset(preset,save_preset(preset,settings)).settings['block_draw_after_play'])
        self.assertIn('No drawing after playing a card',format_rules_overview(build_rules_overview(g)))

    def test_cli_headless_flag_and_sequence(self):
        args=['--players','2','--hand','2','--no-draw-after-play','--json']
        with patch('portable_deck.cli.run_cli',return_value=0) as run:main(args)
        self.assertTrue(run.call_args.args[0].block_draw_after_play)
        script=f"import sys;from portable_deck.cli import main;main({args!r});assert 'tkinter' not in sys.modules"
        result=subprocess.run([sys.executable,'-B','-c',script],input='draw\nplay 1\ndraw\nshow\nend\ndraw\nquit\n',
                              text=True,capture_output=True,timeout=30)
        self.assertEqual(result.returncode,0,result.stderr)
        lines=[json.loads(line) for line in result.stdout.splitlines()]
        self.assertEqual(sum(line.get('code')=='draw_after_play_blocked' for line in lines),1)
        status=next(line['view']['status'] for line in lines if line['type']=='view')
        self.assertTrue(status['draw_closed_after_play'])
