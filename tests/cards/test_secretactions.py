import json
import subprocess
import sys
import unittest
from dataclasses import asdict
from pathlib import Path

from portable_deck.core.game import Game
from portable_deck.core.gamesession import export_session, restore_session
from portable_deck.core.playerview import build_player_personal_piles_view, build_player_table_view


ROOT = Path(__file__).resolve().parents[2]
ROLE_SETUP = {"roles": {"Scout": 1, "Guard": 1},
              "rules": [{"viewer": "Scout", "target": "Guard", "indicator": "Ally", "min": 1, "max": 1}]}


def secret_game():
    game = Game(2, ROOT / "decks/demodeck.json", enable_special_actions=True, enable_undo=True,
                enable_personal_piles=True, personal_pile_count=3,
                personal_pile_settings=[[{"name": "Reserve", "visibility": "hidden", "access": "everyone"},
                                         {"name": "Code", "viewers": [1], "access": "none"},
                                         {"name": "Stock", "visibility": "top"}],
                                        [{"visibility": "private", "access": "everyone",
                                          "slots": [{"access": "none"}]}]],
                allow_peek_hidden_slot=True, allow_blind_swap=True, allow_disguised_swap=True,
                allow_insert_private_draw=True, allow_secret_archive=True, secret_role_setup=ROLE_SETUP)
    game.start(0)
    game.secret_role_assignments = ["Scout", "Guard"]
    game.players[0].hand[:] = ["HandSecret", "ArchiveSecret"]
    game.table_cards[:] = [{"card": "TableSecret", "player": "Player 2", "position": (0, 0), "face_up": False}]
    game.personal_piles[0][0][:] = ["ReserveSecret"]
    game.personal_piles[0][1][:] = ["PrivateCode"]
    game.personal_piles[0][2][:] = ["StockBottom", "StockTop"]
    game.personal_piles[1][0][:] = ["OwnerOnly"]
    game.deck.flat_deck[:] = [f"Draw {index}" for index in range(24)]
    return game


class SecretActionTests(unittest.TestCase):
    def test_pile_access_and_visibility_are_independent(self):
        game = secret_game()
        first = build_player_personal_piles_view(game, 0).piles
        second = build_player_personal_piles_view(game, 1).piles
        self.assertTrue(first[0].accessible)
        self.assertEqual(first[0].cards, (None,))
        self.assertEqual(first[1].cards, (None,))
        self.assertEqual(second[1].cards, ("PrivateCode",))
        self.assertFalse(second[1].accessible)
        self.assertEqual(first[2].cards, (None, "StockTop"))
        self.assertEqual(first[3].cards, (None,))
        self.assertEqual(second[3].cards, ("OwnerOnly",))
        self.assertEqual(first[1].name, "Code")
        self.assertEqual(restore_session(Game, export_session(game)).personal_pile_settings, game.personal_pile_settings)

    def test_peek_has_no_side_effect_and_rejects_other_viewers(self):
        game = secret_game()
        before = game.capture_undo_state()
        session = game.session
        self.assertEqual(session.execute("peek_hidden_slot", slot=("table", 0), viewer=0).value, "TableSecret")
        self.assertEqual(session.execute("peek_hidden_slot", slot=("pile", 0, 0, 0), viewer=0).value, "ReserveSecret")
        self.assertEqual(session.execute("peek_hidden_slot", slot=("table", 0), viewer=1).code, "access_denied")
        self.assertEqual(game.capture_undo_state(), before)

    def test_swaps_keep_public_metadata_and_make_both_disguised_choices_identical(self):
        first, second = ("table", 0), ("pile", 0, 0, 0)
        game = secret_game()
        views = [asdict(build_player_table_view(game, viewer)) for viewer in range(2)]
        result = game.session.execute("blind_swap", first=first, second=second)
        self.assertTrue(result.success)
        self.assertEqual(game.table_cards[0]["card"], "ReserveSecret")
        self.assertEqual(game.personal_piles[0][0], ["TableSecret"])
        self.assertEqual([asdict(build_player_table_view(game, viewer)) for viewer in range(2)], views)
        self.assertNotIn("Secret", repr(result))
        self.assertTrue(game.session.undo())
        swapped = game.session.execute("disguised_swap", first=first, second=second, swap=True)
        self.assertTrue(game.session.undo())
        kept = game.session.execute("disguised_swap", first=first, second=second, swap=False)
        self.assertEqual(swapped, kept)
        self.assertEqual(game.table_cards[0]["card"], "TableSecret")

    def test_private_insertion_archive_mix_and_role_roundtrip(self):
        game = secret_game()
        inserted = game.session.execute("insert_private_draw", card_index=0, position="14")
        self.assertTrue(inserted.success)
        self.assertEqual(game.deck.flat_deck[13], "HandSecret")
        self.assertNotIn("HandSecret", repr(inserted))
        self.assertNotIn("14", repr(inserted))
        archived = game.session.execute("archive_card", card_index=0)
        self.assertTrue(archived.success)
        self.assertNotIn("ArchiveSecret", repr(archived))
        game = restore_session(Game, export_session(game))
        self.assertEqual(game.secret_archive, ["ArchiveSecret"])
        game.draw_piles.add("side", "Side", ["TargetCard"])
        mixed = game.session.execute("mix_archive", draw_pile_id="side")
        self.assertTrue(mixed.success)
        self.assertEqual(game.secret_archive, [])
        self.assertCountEqual(game.draw_piles.get("side").cards, ["ArchiveSecret", "TargetCard"])
        self.assertTrue(game.session.undo())
        self.assertEqual(game.secret_archive, ["ArchiveSecret"])
        private = game.session.execute("read_secret_role", viewer=0)
        self.assertEqual(private.value, {"role": "Scout", "knowledge": [{"player": game.players[1].name, "indicator": "Ally"}]})
        game.secret_role_setup["rules"][0]["min"] = 2
        self.assertEqual(game.session.execute("read_secret_role", viewer=0).value["knowledge"], [])
        self.assertEqual(game.session.execute("read_secret_role", viewer=1).code, "access_denied")
        self.assertNotIn("Scout", repr(game.history))

    def test_cli_json_real_command_stream(self):
        commands = ("show", "peek-slot t:1", "blind-swap t:1 p:1:1:1",
                    "disguise-swap t:1 p:1:1:1 swap", "disguise-swap t:1 p:1:1:1 keep",
                    "insert-private 1 14", "archive 1", "mix-archive", "secret-role", "end", "show", "quit")
        proc = subprocess.run(
            [sys.executable, "-X", "utf8", "-m", "portable_deck.cli", "--json", "--hand", "3",
             "--peek-hidden-slot", "--blind-swap", "--disguised-swap", "--insert-private-draw", "--secret-archive",
             "--personal-zone", "1", "1", '{"name":"Reserve","visibility":"hidden","access":"everyone"}',
             "--initial-personal-pile", "1", "1", "1", "main",
             "--initial-table-cards", "1", "main", "--initial-table-slot", "1", "1", "down",
             "--secret-role-setup", json.dumps(ROLE_SETUP)],
            input="\n".join(commands) + "\n", capture_output=True, encoding="utf-8", cwd=ROOT, timeout=20)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        rows = [json.loads(line) for line in proc.stdout.splitlines()]
        results = [row for row in rows if row["type"] == "result"]
        self.assertEqual([row["action"] for row in results[:6]],
                         ["blind-swap", "disguise-swap", "disguise-swap", "insert-private", "archive", "mix-archive"])
        self.assertTrue(all(row["success"] for row in results), results)
        self.assertEqual(results[1], results[2])
        private = [row for row in rows if row["type"] == "private"]
        self.assertEqual(len(private), 2)
        self.assertIn("card", private[0])
        self.assertIn(private[1]["role"], ROLE_SETUP["roles"])
        for row in (row for row in rows if row["type"] == "view"):
            reserve = row["view"]["personal_piles"]["piles"][0]
            self.assertEqual((reserve["name"], reserve["cards"]), ("Reserve", [None]))
            self.assertIsNone(row["view"]["table"]["cards"][0]["card"])
