import copy
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from portable_deck.core.game import Game
from portable_deck.core.actionerrors import ActionValidationError
from portable_deck.core.sessionstatus import build_session_status
from portable_deck.core.rulesoverview import build_rules_overview, format_rules_overview
from portable_deck.core.settingsvalidation import validate_settings
from portable_deck.app.sessionstorage import save_session, load_session
from portable_deck.app.settingspresets import save_preset, load_preset
from portable_deck.cli import CLIClient, main
from tests.turns.test_turnhandoff import HandoffGUI


class TurnDrawLimitTests(unittest.TestCase):
    def game(self, **options):
        defaults = dict(enable_turn_draw_limit=True, turn_draw_limit=3, enable_undo=True,
                        enable_special_actions=True, allow_draw_multiple_cards=True, allow_search_draw_pile=True,
                        allow_peek_draw_pile=True, allow_choose_next_player=True, allow_skip_next_player=True,
                        allow_reverse_turn_order=True)
        defaults.update(options)
        g = Game(3, str(Path(__file__).resolve().parents[2] / 'decks/demodeck.json'), **defaults)
        g.start(0); g.deck.flat_deck = [f'SECRET_{i}' for i in range(12)]
        g.session.checkpoint_callback = Mock(return_value=None)
        return g

    def test_limit_is_shared_across_main_named_piles_and_searched_cards(self):
        g = self.game(); g.draw_piles.add('reserve', 'Reserve', ['RES_A', 'RES_B'])
        self.assertTrue(g.session.execute('draw_card').success)
        self.assertTrue(g.session.execute('draw_cards', count=1, draw_pile_id='reserve').success)
        preview = g.session.execute('search_draw_pile', draw_pile_id='reserve').value
        self.assertTrue(g.session.execute('take_searched_card', preview_token=preview.token,
                                          card_index=0, draw_pile_id='reserve').success)
        self.assertEqual(g.cards_drawn_this_turn, 3)
        before = copy.deepcopy(g.capture_undo_state())
        for action, parameters in [('draw_card', {}), ('draw_cards', {'count': 1}),
                                   ('take_searched_card', {'preview_token': preview.token, 'card_index': 0})]:
            result = g.session.execute(action, **parameters)
            self.assertFalse(result.success)
            self.assertEqual(result.code, 'draw_limit_exceeded')
            self.assertEqual(g.capture_undo_state(), before)
        self.assertTrue(g.session.execute('search_draw_pile').success)
        self.assertTrue(g.session.execute('peek_draw_pile', count=1).success)
        self.assertNotIn('SECRET', repr(g.history) + repr(g.game_log))

    def test_oversized_batch_is_rejected_before_first_draw_in_model_and_session(self):
        g = self.game(turn_draw_limit=2)
        before = copy.deepcopy(g.capture_undo_state())
        with patch.object(g, 'deal_card_to_current', wraps=g.deal_card_to_current) as draw:
            result = g.session.execute('draw_cards', count=3)
            self.assertFalse(result.success)
            self.assertEqual(result.code, 'draw_limit_exceeded')
            draw.assert_not_called()
            with self.assertRaises(ActionValidationError): g.draw_cards(3)
            draw.assert_not_called()
        self.assertEqual(g.capture_undo_state(), before)
        self.assertFalse(g.undo_stack)
        g.session.checkpoint_callback.assert_not_called()
        self.assertTrue(g.session.execute('draw_cards', count=2).success)
        self.assertEqual(g.cards_drawn_this_turn, 2)
        self.assertEqual(len(g.undo_stack), 1)
        self.assertTrue(g.session.undo())
        self.assertEqual(g.capture_undo_state(), before)

    def test_zero_refuses_direct_draw_and_does_not_trigger_automatic_recycling(self):
        g = self.game(turn_draw_limit=0, enable_linked_recycling=True, allow_recycle_discard_to_deck=True,
                      draw_pile_recycling={'main': dict(personal=False, pile_index=0, automatic=True)})
        g.deck.flat_deck.clear(); g.discard_pile[:] = ['DISCARD_A', 'DISCARD_B']
        before = copy.deepcopy(g.capture_undo_state())
        with patch.object(g, 'recycle_discard_into_deck', wraps=g.recycle_discard_into_deck) as recycle:
            self.assertEqual(g.session.execute('draw_card').code, 'draw_limit_exceeded')
            with self.assertRaises(ActionValidationError): g.deal_card_to_current()
            recycle.assert_not_called()
        self.assertEqual(g.capture_undo_state(), before)

    def test_batch_with_refill_uses_budget_and_undo_restores_both_sources(self):
        g = self.game(turn_draw_limit=2, enable_linked_recycling=True, allow_recycle_discard_to_deck=True,
                      draw_pile_recycling={'main': dict(personal=False, pile_index=0, automatic=True)})
        g.deck.flat_deck = ['TOP']; g.discard_pile[:] = ['RECYCLE_A', 'RECYCLE_B']
        before = copy.deepcopy(g.capture_undo_state())
        self.assertEqual(g.session.execute('draw_cards', count=3).code, 'draw_limit_exceeded')
        self.assertEqual(g.capture_undo_state(), before)
        self.assertTrue(g.session.execute('draw_cards', count=2).success)
        self.assertEqual(g.cards_drawn_this_turn, 2)
        self.assertEqual(len(g.players[0].hand), 2)
        self.assertTrue(g.session.undo())
        self.assertEqual(g.capture_undo_state(), before)

    def test_turn_end_skip_self_pass_and_new_deal_reset_but_reverse_does_not(self):
        for parameters in [{}, dict(next_player=0), dict(next_player=2), dict(skip_next=True)]:
            g = self.game(); g.session.execute('draw_card')
            self.assertTrue(g.session.execute('reverse_turn_order').success)
            self.assertEqual(g.cards_drawn_this_turn, 1)
            before = copy.deepcopy(g.capture_undo_state())
            self.assertTrue(g.session.execute('end_turn', **parameters).success)
            self.assertEqual(g.cards_drawn_this_turn, 0)
            self.assertEqual(build_session_status(g).turn_draw_remaining, 3)
            self.assertTrue(g.session.undo())
            self.assertEqual(g.capture_undo_state(), before)
        g = self.game(allow_new_deal=True); g.session.execute('draw_cards', count=3)
        before = copy.deepcopy(g.capture_undo_state())
        self.assertTrue(g.session.execute('new_deal').success)
        self.assertEqual(g.cards_drawn_this_turn, 0)
        self.assertTrue(g.session.undo())
        self.assertEqual(g.capture_undo_state(), before)

    def test_failed_end_turn_retains_draw_budget_and_failed_draw_rolls_back_it(self):
        g = self.game(enable_end_turn_hand_limit=True, end_turn_hand_limit=0)
        self.assertTrue(g.session.execute('draw_card').success)
        self.assertFalse(g.session.execute('end_turn').success)
        self.assertEqual(build_session_status(g).turn_draw_remaining, 2)
        before = copy.deepcopy(g.capture_undo_state())
        with patch.object(g, 'record_event', side_effect=ValueError('event failed')):
            self.assertFalse(g.session.execute('draw_card').success)
        self.assertEqual(g.capture_undo_state(), before)

    def test_initial_deal_pile_take_and_distributions_are_separate(self):
        g = self.game(turn_draw_limit=0, allow_draw_from_discard=True, enable_personal_piles=True,
                      allow_take_personal_cards=True, allow_deal_cards=True, allow_shared_offer=True)
        g.discard_pile[:] = ['DISCARD']; g.personal_piles[0][0] = ['PILE']
        self.assertEqual(g.session.execute('draw_from_discard', source_index=0).code, 'draw_limit_exceeded')
        self.assertTrue(g.session.execute('take_personal_cards', owner=0, pile_index=0, card_indices=[0]).success)
        self.assertTrue(g.session.execute('deal_cards', count=1).success)
        self.assertTrue(g.session.execute('start_shared_offer').success)
        for _ in range(3): self.assertTrue(g.session.execute('choose_shared_offer', card_index=0).success)
        self.assertEqual(g.cards_drawn_this_turn, 0)
        fresh = Game(3, 'decks/demodeck.json', enable_turn_draw_limit=True, turn_draw_limit=0)
        fresh.start(2)
        self.assertEqual([len(p.hand) for p in fresh.players], [2, 2, 2])
        self.assertEqual(fresh.cards_drawn_this_turn, 0)

    def test_discard_draw_shares_budget_survives_save_and_resets_with_undo(self):
        g = self.game(turn_draw_limit=2, allow_draw_from_discard=True)
        g.discard_pile[:] = ['DISCARD_A', 'DISCARD_B']
        self.assertTrue(g.session.execute('draw_from_discard', source_index=0).success)
        self.assertEqual(g.discard_draws_this_turn, 1)
        self.assertTrue(g.session.execute('draw_card').success)
        self.assertEqual(build_session_status(g).cards_drawn_this_turn, 2)
        self.assertEqual(g.session.execute('draw_from_discard', source_index=0).code, 'draw_limit_exceeded')
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'save.json'; save_session(g, path)
            loaded = load_session(Game, path)
            self.assertEqual(build_session_status(loaded).turn_draw_remaining, 0)
            self.assertTrue(loaded.session.execute('end_turn').success)
            self.assertEqual(loaded.discard_draws_this_turn, 0)
            self.assertTrue(loaded.session.undo())
            self.assertEqual(build_session_status(loaded).turn_draw_remaining, 0)
        self.assertTrue(g.session.undo())
        self.assertEqual(build_session_status(g).turn_draw_remaining, 1)

    def test_disabled_rule_and_status_rules_privacy(self):
        g = self.game(enable_turn_draw_limit=False, turn_draw_limit=0)
        self.assertTrue(g.session.execute('draw_cards', count=4).success)
        self.assertIsNone(build_session_status(g).turn_draw_limit)
        g = self.game(); g.session.execute('draw_card')
        status = build_session_status(g)
        self.assertEqual((status.turn_draw_limit, status.cards_drawn_this_turn, status.turn_draw_remaining), (3, 1, 2))
        rules = format_rules_overview(build_rules_overview(g))
        self.assertIn('Maximum cards drawn per turn: 3', rules)
        self.assertNotIn('SECRET', rules)

    def test_save_undo_restart_legacy_defaults_and_malformed_counters(self):
        g = self.game(); g.session.execute('draw_cards', count=2)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'save.json'; save_session(g, path)
            loaded = load_session(Game, path)
            self.assertTrue(loaded.enable_turn_draw_limit)
            self.assertEqual(build_session_status(loaded).turn_draw_remaining, 1)
            self.assertTrue(loaded.session.undo())
            self.assertEqual(build_session_status(loaded).turn_draw_remaining, 3)
            restarted = loaded.restart()
            self.assertTrue(restarted.enable_turn_draw_limit)
            self.assertEqual(restarted.cards_drawn_this_turn, 0)
            original = json.loads(path.read_text(encoding='utf-8'))
            data = copy.deepcopy(original); del data['enable_turn_draw_limit']; del data['turn_draw_limit']
            path.write_text(json.dumps(data), encoding='utf-8')
            self.assertFalse(load_session(Game, path).enable_turn_draw_limit)
            for count in [-1, True, 1.5, '2']:
                data = copy.deepcopy(original); data['cards_drawn_this_turn'] = count
                path.write_text(json.dumps(data), encoding='utf-8')
                with self.assertRaises(ValueError): load_session(Game, path)
            settings = dict(num_players=3, enable_turn_draw_limit=True, turn_draw_limit=0)
            preset = Path(folder) / 'preset.json'
            self.assertEqual(load_preset(preset, save_preset(preset, settings)).settings['turn_draw_limit'], 0)
        for maximum in [-1, True, None, '2', 1.5]:
            with self.assertRaises(ValueError): self.game(turn_draw_limit=maximum)
            with self.assertRaises(ValueError): validate_settings(dict(num_players=3, turn_draw_limit=maximum))

    def test_gui_prompt_caps_count_and_rechecks_after_user_input(self):
        g = self.game(turn_draw_limit=2); gui = HandoffGUI(g, enabled=False)
        with patch('tkinter.simpledialog.askinteger', return_value=1) as question:
            self.assertTrue(gui.draw_multiple_cards().success)
        self.assertEqual(question.call_args.kwargs['maxvalue'], 2)
        def consume(*_, **__): g.session.execute('draw_card'); return 1
        with patch('tkinter.simpledialog.askinteger', side_effect=consume), patch(
                'portable_deck.ui.gameguiactions.messagebox.showwarning'):
            self.assertFalse(gui.draw_multiple_cards().success)
        self.assertEqual(len(g.players[0].hand), 2)

    def test_cli_headless_flag_and_budget_failures(self):
        args = ['--players', '2', '--hand', '0', '--turn-draw-limit', '2', '--draw-multiple-cards', '--json']
        with patch('portable_deck.cli.run_cli', return_value=0) as run: main(args)
        self.assertTrue(run.call_args.args[0].enable_turn_draw_limit)
        script = f"import sys;from portable_deck.cli import main;main({args!r});assert 'tkinter' not in sys.modules"
        result = subprocess.run([sys.executable, '-B', '-c', script],
                                input='draw-many 3\ndraw-many 2\ndraw\nshow\nend\ndraw\nquit\n', text=True,
                                capture_output=True, timeout=30, cwd=Path(__file__).resolve().parents[2])
        self.assertEqual(result.returncode, 0, result.stderr)
        lines = [json.loads(line) for line in result.stdout.splitlines()]
        self.assertEqual(sum(line.get('code') == 'draw_limit_exceeded' for line in lines), 2)
        view = next(line['view'] for line in lines if line['type'] == 'view')
        self.assertEqual(view['status']['turn_draw_remaining'], 0)
        self.assertTrue(any(line.get('action') == 'draw_card' and line['success'] for line in lines))
        with patch('sys.stderr', new_callable=io.StringIO):
            with self.assertRaises(SystemExit): main(['--turn-draw-limit', '-1'])
