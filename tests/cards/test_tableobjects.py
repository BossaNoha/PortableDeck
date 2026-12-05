import io
import json
import unittest

from portable_deck.cli import CLIClient
from portable_deck.core.deck import Deck
from portable_deck.core.game import Game
from portable_deck.core.gamesession import export_session, restore_session


# Embedded 1x1 GIF. Two different encodings let the tests distinguish sides.
FRONT = "data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7"
BACK = "data:image/gif;base64,R0lGODlhAQABAIAAAP8AAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7"


def table_game():
    deck = Deck.from_definition({
        "types": ["Icons"], "cards": [["Sun"] * 9],
        "artwork": {"Sun of Icons": {"image": FRONT, "back": BACK}},
    })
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
        view = next(row["view"] for row in run("show") if row["type"] == "view")
        self.assertEqual(view["table"]["cards"][0]["artwork"], FRONT)
        for command in ('add-face 1 Moon', 'set-face 1 Moon', 'card-status 1 exhausted',
                        'card-marker 1 shield add', 'card-counter 1 damage 3',
                        'card-counter 1 strength 5', 'attach-card 2 1',
                        'attach-token 1 energy', 'card-control 1 2'):
            run(command)
        self.assertEqual(len(game.table_cards), 1)
        details = run("inspect-card 1")[0]["message"]
        for item in ("Moon", "exhausted", "shield", "damage=3", "strength=5", "energy", "control: Player2"):
            self.assertIn(item, details)
        run("create-token Piece")
        run("copy-card 1")
        self.assertNotEqual(game.table_cards[2]["card"].instance_id, original.instance_id)
        run("remove-object 3")
        run("remove-object 2")
        run("queue-effect Wait 1")
        run("queue-effect Later")
        pending = restore_session(Game, json.loads(json.dumps(export_session(game))))
        self.assertEqual(pending.reaction_queue[0]["target"], original.instance_id)
        self.assertEqual([effect["label"] for effect in pending.reaction_queue], ["Wait", "Later"])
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
        run("finish-effect 2 resolve")
        run("finish-effect 1 cancel")
        self.assertTrue(any("Resolved effect: Later" in line for line in game.game_log))
        self.assertTrue(any("Cancelled effect: Wait" in line for line in game.game_log))
        run("return-control 1")

        restored = restore_session(Game, json.loads(json.dumps(export_session(game))))
        restored_host = restored.table_cards[0]["card"]
        self.assertEqual(restored_host.instance_id, original.instance_id)
        self.assertEqual(restored.card_states[restored_host.instance_id]["attachments"][0].instance_id,
                         duplicate.instance_id)
        self.assertEqual(restored.card_states[restored_host.instance_id]["counters"], {"damage": 3, "strength": 5})
        self.assertTrue(restored.session.undo())
        self.assertEqual(restored.card_states[restored_host.instance_id]["controller"], 1)

    def test_hidden_back_and_attachment_survive_moving_through_hand(self):
        game = table_game()
        cli = CLIClient(game, io.StringIO())
        host = game.players[0].hand[0]
        self.assertTrue(game.session.execute("play_face_down", card_index=0).success)
        from portable_deck.core.playerview import build_player_table_view
        hidden = build_player_table_view(game, 0).cards[0]
        self.assertIsNone(hidden.card)
        self.assertEqual(hidden.artwork, BACK)
        self.assertFalse(game.session.execute("flip_table_card", card_index=9).success)
        self.assertTrue(game.session.execute("flip_table_card", card_index=0).success)
        cli.command("attach-token 1 Energy")
        self.assertTrue(game.session.execute("take_table_card", card_index=0).success)
        self.assertEqual(game.players[0].hand[-1].instance_id, host.instance_id)
        self.assertTrue(game.session.execute("play_card", card_index=2).success)
        self.assertIn("Energy", build_player_table_view(game, 0).cards[0].card)
