import io
import json
import random
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from portable_deck.app.sessionstorage import load_session, save_session
from portable_deck.cli import CLIClient, main
from portable_deck.core.game import Game
from portable_deck.core.playersessionview import build_player_session_view


class TablePeekTests(unittest.TestCase):
    def cabo_game(self, **overrides):
        settings = dict(
            enable_initial_table_cards=True, initial_table_card_count=8,
            enable_initial_table_layout=True,
            initial_table_layout=[
                {"position": [row, column], "face_up": False}
                for row in range(2) for column in range(4)
            ],
            enable_special_actions=True, allow_peek_table_card=True, enable_undo=True,
            allow_positioned_play=True, allow_move_cards_on_table=True,
            occupied_slot_action="swap", allow_take_from_table=True,
            enable_flipping=True, allow_flip_table=True, allow_face_down_table_cards=True,
        )
        settings.update(overrides)
        game = Game(2, str(Path(__file__).resolve().parents[2] / "decks/demodeck.json"), **settings)
        with patch("portable_deck.core.drawpile.random.shuffle", random.Random(0).shuffle):
            game.start(0)
        return game

    def assert_hidden(self, game):
        for viewer in (0, 1):
            view = build_player_session_view(game, viewer)
            self.assertEqual([slot.card for slot in view.table.cards], [None] * 8)
            self.assertEqual([slot.position for slot in view.table.cards],
                             [(row, column) for row in range(2) for column in range(4)])

    def test_cabo_peek_spy_handoff_and_restore(self):
        game = self.cabo_game()
        before = game.capture_undo_state()
        game.session.checkpoint_callback = Mock(return_value=None)
        output = io.StringIO()
        cli = CLIClient(game, output, structured=True, confirm_next_turn=True)

        def command(line):
            output.seek(0)
            output.truncate()
            cli.command(line)
            return [json.loads(record) for record in output.getvalue().splitlines()]

        identity = game.table_cards[0]["card"]
        self.assertEqual(command("peek-table 1"), [
            dict(type="result", action="peek_table_card", success=True, changed=False,
                 message="Private table-card preview ready.", code="", messages=[],
                 checkpoint_error=None),
            dict(type="private_table_peek", preview=dict(viewer=0, card=identity)),
        ])
        self.assert_hidden(game)
        self.assertEqual(game.capture_undo_state(), before)
        self.assertFalse(game.undo_stack)
        game.session.checkpoint_callback.assert_not_called()

        command("end")
        self.assertFalse(any(record["type"] == "private_table_peek" for record in command("peek-table 1")))
        command("ready")
        self.assertEqual(game.current_player_index, 1)
        self.assert_hidden(game)
        after_handoff = game.capture_undo_state()
        checkpoint_count = game.session.checkpoint_callback.call_count
        self.assertIn(dict(type="private_table_peek", preview=dict(viewer=1, card=identity)),
                      command("peek-table 1"))
        self.assertEqual(game.capture_undo_state(), after_handoff)
        self.assertNotIn(identity, repr(game.history) + repr(game.game_log))
        self.assert_hidden(game)
        self.assertEqual(game.session.checkpoint_callback.call_count, checkpoint_count)

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "game.json"
            save_session(game, path)
            saved = json.loads(path.read_text(encoding="utf-8"))
            self.assertNotIn("private_table_peek", repr(saved))
            loaded = load_session(Game, path)
            del saved["allow_peek_table_card"]
            path.write_text(json.dumps(saved), encoding="utf-8")
            self.assertFalse(load_session(Game, path).allow_peek_table_card)
        self.assertTrue(loaded.allow_peek_table_card)
        self.assertEqual(loaded.capture_undo_state(), after_handoff)
        self.assert_hidden(loaded)
        self.assertTrue(loaded.session.undo())
        self.assertEqual(loaded.capture_undo_state(), before)
        self.assert_hidden(loaded)

    def test_peek_has_independent_permission_and_checks_selection(self):
        game = self.cabo_game(enable_flipping=False, allow_take_from_table=False,
                              allow_move_cards_on_table=False, allow_positioned_play=False)
        session = game.session
        for action in ("flip_table_card", "take_table_card", "move_table_card"):
            self.assertEqual(session.execute(action, card_index=0).code, "action_disabled")
        self.assertTrue(session.execute("peek_table_card", card_index=0).success)
        for index in (None, True, -1, 8, "0"):
            result = session.execute("peek_table_card", card_index=index)
            self.assertFalse(result.success)
            self.assertIsNone(result.value)
        game.table_cards[0]["face_up"] = True
        self.assertEqual(session.execute("peek_table_card", card_index=0).code, "card_face_up")
        game.allow_peek_table_card = False
        self.assertEqual(session.execute("peek_table_card", card_index=1).code, "action_disabled")

    def test_cli_option_enables_peek(self):
        with patch("portable_deck.cli.run_cli", return_value=0) as run:
            main(["--players", "2", "--hand", "0", "--initial-table-slot", "1", "1", "down",
                  "--peek-table-card"])
        game = run.call_args.args[0]
        self.assertTrue(game.session.execute("peek_table_card", card_index=0).success)
