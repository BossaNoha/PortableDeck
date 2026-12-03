import copy
import io
import json
import subprocess
import sys
import tempfile
import unittest
from dataclasses import asdict
from pathlib import Path
from unittest.mock import Mock, patch

from portable_deck.core.game import Game
from portable_deck.core.actionerrors import ActionValidationError
from portable_deck.core.sessionstatus import build_session_status
from portable_deck.core.rulesoverview import build_rules_overview, format_rules_overview
from portable_deck.core.settingsvalidation import validate_settings
from portable_deck.app.turnhandoff import TurnHandoffController
from portable_deck.app.sessionstorage import save_session, load_session
from portable_deck.app.settingspresets import save_preset, load_preset
from portable_deck.cli import CLIClient, main


class EndTurnHandLimitTests(unittest.TestCase):
    def game(self, **options):
        defaults = dict(enable_end_turn_hand_limit=True, end_turn_hand_limit=2, enable_undo=True,
                        allow_choose_next_player=True, allow_skip_next_player=True, allow_reverse_turn_order=True)
        defaults.update(options)
        g = Game(3, str(Path(__file__).resolve().parents[2] / 'decks/demodeck.json'), **defaults)
        g.start(0)
        g.players[0].hand = ['SECRET_A', 'SECRET_B', 'SECRET_C']
        g.session.checkpoint_callback = Mock(return_value=None)
        return g

    def test_automatic_manual_self_pass_and_skip_block_without_side_effects(self):
        for parameters in [{}, dict(next_player=2), dict(next_player=0), dict(skip_next=True)]:
            g = self.game(); g.cards_drawn_this_turn = 1
            before = copy.deepcopy(g.capture_undo_state())
            result = g.session.execute('end_turn', **parameters)
            self.assertFalse(result.success)
            self.assertEqual(result.code, 'hand_limit_exceeded')
            self.assertIn('3 cards', result.message)
            self.assertIn('limit is 2', result.message)
            self.assertNotIn('SECRET', repr(result))
            self.assertEqual(g.capture_undo_state(), before)
            self.assertFalse(g.undo_stack)
            g.session.checkpoint_callback.assert_not_called()
            self.assertFalse(g.session.next_player_options().allowed)

    def test_direct_model_turn_end_cannot_bypass_limit(self):
        for parameters in [{}, dict(next_player=1), dict(skip_next=True)]:
            g = self.game(); before = copy.deepcopy(g.capture_undo_state())
            with self.assertRaises(ActionValidationError) as raised:
                g.finish_turn(**parameters)
            self.assertEqual(raised.exception.code, 'hand_limit_exceeded')
            self.assertEqual(g.capture_undo_state(), before)

    def test_at_limit_and_below_allow_all_turn_end_modes(self):
        for count in [0, 1, 2]:
            for parameters, following in [({}, 1), (dict(next_player=2), 2), (dict(next_player=0), 0), (dict(skip_next=True), 2)]:
                g = self.game(); g.players[0].hand = g.players[0].hand[:count]
                before = copy.deepcopy(g.capture_undo_state())
                result = g.session.execute('end_turn', **parameters)
                self.assertTrue(result.success, result.message)
                self.assertEqual(g.current_player_index, following)
                self.assertEqual(len(g.undo_stack), 1)
                self.assertTrue(g.session.undo())
                self.assertEqual(g.capture_undo_state(), before)

    def test_zero_requires_empty_hand_disabled_rule_does_not_limit(self):
        g = self.game(end_turn_hand_limit=0)
        self.assertFalse(g.session.execute('end_turn').success)
        g.players[0].hand.clear()
        self.assertTrue(g.session.execute('end_turn').success)
        g = self.game(enable_end_turn_hand_limit=False, end_turn_hand_limit=0)
        self.assertTrue(g.session.execute('end_turn').success)
        self.assertIsNone(build_session_status(g).end_turn_hand_limit)

    def test_card_gain_stays_legal_and_discard_reenables_end_turn(self):
        g = self.game()
        before = len(g.players[0].hand)
        self.assertTrue(g.session.execute('draw_card').success)
        self.assertEqual(len(g.players[0].hand), before + 1)
        self.assertFalse(g.session.end_turn_availability().allowed)
        self.assertTrue(g.session.execute('discard_card', card_index=0).success)
        self.assertFalse(g.session.end_turn_availability().allowed)
        self.assertTrue(g.session.execute('discard_card', card_index=0).success)
        self.assertTrue(g.session.end_turn_availability().allowed)
        self.assertEqual(build_session_status(g).hand_limit_excess, 0)
        self.assertTrue(g.session.undo())
        self.assertFalse(g.session.end_turn_availability().allowed)

    def test_only_current_active_hand_is_limited_and_leaving_remains_possible(self):
        g = self.game(enable_player_leaving=True)
        self.assertTrue(g.session.execute('leave_session').success)
        self.assertEqual(g.left_players, [0])
        self.assertEqual(g.current_player_index, 1)
        self.assertTrue(g.session.end_turn_availability().allowed)
        g = self.game()
        g.players[0].hand.clear(); g.players[1].hand = ['Other'] * 10
        self.assertTrue(g.session.execute('end_turn').success)
        self.assertEqual(g.current_player_index, 1)
        self.assertFalse(g.session.end_turn_availability().allowed)

    def test_status_and_rules_describe_limit_without_card_names(self):
        g = self.game()
        status = build_session_status(g)
        self.assertEqual((status.end_turn_hand_limit, status.hand_limit_excess), (2, 1))
        self.assertNotIn('SECRET', json.dumps(asdict(status)))
        rules = format_rules_overview(build_rules_overview(g))
        self.assertIn('Maximum hand size when ending the turn: 2', rules)
        self.assertNotIn('SECRET', rules)

    def test_handoff_and_skip_revalidate_after_confirmation_was_opened(self):
        for skip in [False, True]:
            g = self.game(); g.players[0].hand.pop()
            flow = TurnHandoffController(g.session, enabled=True, confirm_skip=skip)
            result = flow.request(lambda: g.session.execute('end_turn', skip_next=skip), skip_next=skip)
            self.assertTrue(flow.pending)
            g.players[0].hand.append('LATE_CARD')
            before = copy.deepcopy(g.capture_undo_state())
            result = flow.confirm_skip() if skip else flow.confirm()
            self.assertFalse(result.success)
            self.assertEqual(result.code, 'hand_limit_exceeded')
            self.assertTrue(flow.pending)
            self.assertEqual(g.capture_undo_state(), before)
            self.assertTrue(flow.cancel().success)
        g = self.game()
        flow = TurnHandoffController(g.session, enabled=True)
        result = flow.request(lambda: g.session.execute('end_turn'))
        self.assertFalse(result.success)
        self.assertFalse(flow.pending)

    def test_save_undo_restart_new_deal_presets_and_legacy_default(self):
        g = self.game(enable_special_actions=True, allow_new_deal=True)
        self.assertTrue(g.session.execute('discard_card', card_index=0).success)
        self.assertTrue(g.session.execute('end_turn').success)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'save.json'; save_session(g, path)
            loaded = load_session(Game, path)
            self.assertTrue(loaded.enable_end_turn_hand_limit)
            self.assertEqual(loaded.end_turn_hand_limit, 2)
            self.assertTrue(loaded.session.undo())
            self.assertTrue(loaded.session.end_turn_availability().allowed)
            self.assertTrue(loaded.session.undo())
            self.assertFalse(loaded.session.end_turn_availability().allowed)
            restarted = loaded.restart()
            self.assertTrue(restarted.enable_end_turn_hand_limit)
            self.assertEqual(restarted.end_turn_hand_limit, 2)
            self.assertTrue(loaded.session.execute('new_deal').success)
            self.assertEqual(loaded.end_turn_hand_limit, 2)
            data = json.loads(path.read_text(encoding='utf-8'))
            del data['enable_end_turn_hand_limit']; del data['end_turn_hand_limit']
            path.write_text(json.dumps(data), encoding='utf-8')
            legacy = load_session(Game, path)
            self.assertFalse(legacy.enable_end_turn_hand_limit)
            self.assertEqual(legacy.end_turn_hand_limit, 7)
            data['end_turn_hand_limit'] = -1
            path.write_text(json.dumps(data), encoding='utf-8')
            with self.assertRaises(ValueError): load_session(Game, path)
            values = dict(num_players=3, enable_end_turn_hand_limit=True, end_turn_hand_limit=0)
            preset = Path(folder) / 'preset.json'
            self.assertEqual(load_preset(preset, save_preset(preset, values)).settings['end_turn_hand_limit'], 0)

    def test_bad_limit_and_flag_types_rejected(self):
        for limit in [-1, True, 1.5, '2', None]:
            with self.assertRaises(ValueError): self.game(end_turn_hand_limit=limit)
            with self.assertRaises(ValueError): validate_settings(dict(num_players=3, end_turn_hand_limit=limit))
        with self.assertRaises(ValueError): self.game(enable_end_turn_hand_limit=1)

    def test_cli_flag_errors_zero_headless_and_ready_only_reveal(self):
        g = self.game(); out = io.StringIO(); client = CLIClient(g, out, structured=True, confirm_next_turn=True)
        for command in ['end', 'end 3', 'skip']:
            client.command(command)
            self.assertEqual(g.current_player_index, 0)
            self.assertFalse(client.turn_flow.pending)
        self.assertNotIn('SECRET', out.getvalue())
        client.command('discard-many shared 1 1 2')  # Disabled batch must not bypass the limit.
        self.assertEqual(len(g.players[0].hand), 3)
        g = self.game(enable_special_actions=True, allow_new_deal=True, starting_player_extra_cards=3)
        out = io.StringIO(); client = CLIClient(g, out, structured=True, confirm_next_turn=True)
        client.command('new-deal')
        self.assertTrue(client.turn_flow.pending)
        self.assertGreater(len(g.players[0].hand), g.end_turn_hand_limit)
        client.command('ready')
        self.assertFalse(client.turn_flow.pending)
        self.assertFalse(g.session.end_turn_availability().allowed)
        args = ['--players', '2', '--hand', '3', '--end-turn-hand-limit', '2', '--json']
        with patch('portable_deck.cli.run_cli', return_value=0) as run: main(args)
        self.assertEqual(run.call_args.args[0].end_turn_hand_limit, 2)
        script = f"import sys;from portable_deck.cli import main;main({args!r});assert 'tkinter' not in sys.modules"
        result = subprocess.run([sys.executable, '-B', '-c', script],
                                input='end\ndiscard-many shared 1 1 2\nplay 1\nend\nquit\n', text=True,
                                capture_output=True, timeout=30, cwd=Path(__file__).resolve().parents[2])
        self.assertEqual(result.returncode, 0, result.stderr)
        lines = [json.loads(line) for line in result.stdout.splitlines()]
        self.assertTrue(any(line.get('code') == 'hand_limit_exceeded' for line in lines))
        self.assertTrue(any(line.get('action') == 'end_turn' and line['success'] for line in lines))
        with patch('portable_deck.cli.run_cli', return_value=0) as run: main(['--end-turn-hand-limit', '0'])
        self.assertEqual(run.call_args.args[0].end_turn_hand_limit, 0)
        with patch('sys.stderr', new_callable=io.StringIO):
            with self.assertRaises(SystemExit): main(['--end-turn-hand-limit', '-1'])
