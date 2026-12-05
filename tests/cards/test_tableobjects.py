import io
import json
import unittest

from portable_deck.cli import CLIClient
from portable_deck.core.deck import Deck
from portable_deck.core.game import Game
from portable_deck.core.gamesession import export_session, restore_session


def table_game():
    deck = Deck.from_definition({"types": ["Icons"], "cards": [["Sun"] * 9]})
    game = Game(2, deck, enable_table=True, enable_undo=True, allow_take_from_table=True,
                allow_face_down_table_cards=True, enable_flipping=True, allow_flip_table=True,
                allow_move_cards_on_table=True)
    game.start(3)
    return game


class TableObjectsCLITests(unittest.TestCase):
    def test_commands_drive_physical_cards_and_reactions(self):
        game = table_game()
        output = io.StringIO()
        cli = CLIClient(game, output, structured=True, confirm_next_turn=True)

        def run(line, success=True):
            output.seek(0)
            output.truncate()
            self.assertTrue(cli.command(line))
            rows = [json.loads(row) for row in output.getvalue().splitlines()]
            results = [row for row in rows if row["type"] == "result"]
            if results:
                self.assertEqual(results[0]["success"], success, rows)
            return rows

        original, duplicate = game.players[0].hand[:2]
        self.assertNotEqual(original.instance_id, duplicate.instance_id)
        run("play 1")
        run("play 1")
        self.assertEqual(game.table_cards[0]["card"].instance_id, original.instance_id)
        run("card-control 1 2")
        details = run("inspect-card 1")[0]["message"]
        self.assertIn("owner: Player1", details)
        self.assertIn("control: Player2", details)
        run("create-token Piece")
        run("copy-card 1")
        self.assertNotEqual(game.table_cards[3]["card"].instance_id, original.instance_id)
        run("remove-object 4")
        run("remove-object 3")
        run("react-as 2")
        self.assertTrue(cli.turn_flow.pending)
        run("show", False)
        run("ready")
        self.assertFalse(game.session.end_turn_availability().allowed)
        run("draw")
        self.assertEqual(game.cards_drawn_this_turn, 1)
        run("return-reaction")
        run("ready")
        self.assertEqual(game.current_player_index, 0)
        self.assertEqual(game.cards_drawn_this_turn, 0)
        self.assertEqual(game.cards_played_this_turn, 2)
        run("return-control 1")

        restored = restore_session(Game, json.loads(json.dumps(export_session(game))))
        restored_host = restored.table_cards[0]["card"]
        self.assertEqual(restored_host.instance_id, original.instance_id)
        self.assertEqual(restored.table_cards[1]["card"].instance_id, duplicate.instance_id)
        self.assertTrue(restored.session.undo())
        self.assertEqual(restored.card_states[restored_host.instance_id]["controller"], 1)

    def test_hidden_card_keeps_identity_when_moved_through_hand(self):
        game = table_game()
        host = game.players[0].hand[0]
        self.assertTrue(game.session.execute("play_face_down", card_index=0).success)
        from portable_deck.core.playerview import build_player_table_view
        hidden = build_player_table_view(game, 0).cards[0]
        self.assertIsNone(hidden.card)
        self.assertFalse(game.session.execute("flip_table_card", card_index=9).success)
        self.assertTrue(game.session.execute("flip_table_card", card_index=0).success)
        self.assertTrue(game.session.execute("take_table_card", card_index=0).success)
        self.assertEqual(game.players[0].hand[-1].instance_id, host.instance_id)
        self.assertTrue(game.session.execute("play_card", card_index=2).success)
        self.assertEqual(game.table_cards[0]["card"].instance_id, host.instance_id)


    def test_removed_operations_are_absent_from_help(self):
        output = io.StringIO()
        cli = CLIClient(table_game(), output)
        cli.command("help")
        for operation in ("queue-effect", "finish-effect", "attach-card", "attach-token", "detach",
                          "card-counter", "card-status", "card-marker", "add-face", "set-face"):
            with self.subTest(operation=operation):
                self.assertNotIn(operation, output.getvalue())
