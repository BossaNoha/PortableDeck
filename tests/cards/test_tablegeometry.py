import io
import json
import unittest

from portable_deck.cli import CLIClient
from portable_deck.core.game import Game
from portable_deck.core.gamesession import export_session, restore_session
from portable_deck.core.playerview import build_player_table_view
from tests.cards.test_tableobjects import table_game


class GeometryCLITests(unittest.TestCase):
    def setUp(self):
        self.game = table_game()
        self.output = io.StringIO()
        self.cli = CLIClient(self.game, self.output, structured=True)
        self.run_command("play 1")
        self.run_command("play 1")

    def run_command(self, command, success=True):
        self.output.seek(0)
        self.output.truncate()
        self.assertTrue(self.cli.command(command))
        rows = [json.loads(row) for row in self.output.getvalue().splitlines()]
        result = next(row for row in rows if row["type"] == "result")
        self.assertEqual(result["success"], success, (command, rows))
        return result["message"]

    def test_rotation_placement_and_parts_survive_save_and_flip(self):
        game = self.game
        original = game.table_cards[0]["card"].instance_id
        for angle in (90, 180, 270, 0, 90):
            self.run_command(f"rotate-card 1 {angle}")
            self.assertIn(f"rotation {angle} degrees", self.run_command("inspect-card 1"))
        self.run_command("rotate-card 1 45", success=False)
        self.run_command("place-card 2 -120 0 3")
        self.run_command('card-part 1 "left symbol" 0 0 25 100')
        self.run_command("card-part 1 overflow 90 0 11 100", success=False)
        self.run_command("active-part 1 top")
        self.run_command('active-part 1 "part:left symbol"')
        self.assertIn("Set active area of table card 1 to part:left symbol.", game.game_log[-1])
        self.assertTrue(game.session.execute("flip_table_card", card_index=0).success)
        hidden = build_player_table_view(game, 0).cards[0]
        self.assertEqual(hidden.rotation, 90)
        self.assertIsNone(hidden.card)
        self.assertEqual(hidden.parts, ())
        self.assertIsNone(hidden.active_region)
        self.assertNotIn("left symbol", self.run_command("inspect-card 1"))
        self.assertTrue(game.session.execute("flip_table_card", card_index=0).success)
        restored = restore_session(Game, json.loads(json.dumps(export_session(game))))
        self.assertEqual(restored.table_cards[0]["card"].instance_id, original)
        view = build_player_table_view(restored, 0)
        self.assertEqual(view.cards[0].active_region, (0, 0, 25, 100))
        self.assertEqual(view.cards[1].offset, (-120, 0))
        self.assertEqual(view.cards[1].layer, 3)
        self.run_command('remove-part 1 "left symbol"')
        self.assertNotIn("active:", self.run_command("inspect-card 1"))
        self.run_command("undo")
        self.assertIn("active: part:left symbol", self.run_command("inspect-card 1"))

    def test_splay_counts_only_visible_active_parts_and_relations_use_stable_references(self):
        self.run_command("card-part 1 West 0 0 25 25")
        self.run_command("card-part 1 East 75 0 25 25")
        self.run_command("card-part 1 South 40 75 10 25")
        self.run_command("splay-pile left 1,1", success=False)
        for direction, visible in (("left", ("West",)), ("right", ("East",)),
                                   ("up", ("West", "East"))):
            self.run_command(f"splay-pile {direction} 1,2")
            result = self.run_command("visible-parts 1")
            self.assertIn(f"{len(visible)} visible active part(s)", result)
            for name in visible:
                self.assertIn(name, result)
        self.run_command("active-part 1 bottom")
        self.assertIn("0 visible active part(s)", self.run_command("visible-parts 1"))
        self.run_command("unsplay-pile 2")
        self.run_command("relate 1 2 link open")
        self.run_command("relate 1 2 link blocked")
        self.run_command("relate 1 2 in")
        self.run_command("relate 2 1 distance 3")
        self.run_command("relate 1 2 distance -1", success=False)
        self.assertIn("#1 -> #2: link (blocked)", self.run_command("spatial-relations 2"))
        self.game = restore_session(Game, json.loads(json.dumps(export_session(self.game))))
        self.cli = CLIClient(self.game, self.output, structured=True)
        self.game.table_cards.reverse()
        self.assertIn("#2 -> #1: in", self.run_command("spatial-relations"))
        self.assertIn("#1 -> #2: distance (3)", self.run_command("spatial-relations"))
        self.run_command("remove-relation 2 1 in")
        self.assertNotIn(": in", self.run_command("spatial-relations"))
