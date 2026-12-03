import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from portable_deck.app.mainmenu import MainMenu
from portable_deck.app.newgame import create_game
from portable_deck.app.seating import Seating, SeatingStore, assign_game_names, matching_names
from portable_deck.app.sessionstorage import load_game_with_origin, save_session
from portable_deck.app.settings import DEFAULT_SETTINGS
from portable_deck.app.settingspresets import load_preset, save_preset
from portable_deck.core.game import Game


class SeatingTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.store = SeatingStore(self.root)
        self.first = Seating.create("Friday", ["Alice", "Bob"], DEFAULT_SETTINGS)
        self.second = Seating.create("Sunday", ["Bob", "Cara"], DEFAULT_SETTINGS)

    def test_roundtrip_roster_settings_and_last_session(self):
        changed = self.first.with_roster("Friday night", ["Bob", "Cara", "Dave"])
        self.store.save(changed)
        self.store.save(self.second)
        self.store.remember(changed)
        resumed = self.store.resume()
        self.assertEqual(resumed.id, self.first.id)
        self.assertEqual(resumed.name, "Friday night")
        self.assertEqual(resumed.players, ("Bob", "Cara", "Dave"))
        self.assertEqual(resumed.settings["num_players"], 3)
        self.assertEqual(len(self.store.entries()), 2)
        with self.assertRaisesRegex(ValueError, "unique"):
            changed.with_roster("Duplicate", ["Alice", "ALICE"])

    def test_legacy_game_is_rejected_as_session(self):
        path = self.root / "old.json"
        save_session(create_game(self.first.game_settings()), path)
        with self.assertRaisesRegex(ValueError, "current session format"):
            self.store.load(path)

    def test_matching_order_case_count_and_undo_names(self):
        game = create_game(self.first.game_settings())
        hand = list(game.players[0].hand)
        game.undo_stack.append(game.capture_undo_state())
        same = self.first.with_roster("Same roster", ["BOB", "ALICE"])
        self.assertEqual(matching_names(game, same), ["ALICE", "BOB"])
        self.assertIsNone(matching_names(game, self.second))
        with self.assertRaisesRegex(ValueError, "session has 1"):
            matching_names(game, self.first.with_roster("Too small", ["Bob"]))
        with self.assertRaisesRegex(ValueError, "exactly one"):
            assign_game_names(game, self.second, ["Bob", "Bob"])
        assign_game_names(game, self.second, ["Cara", "Bob"])
        self.assertEqual(game.players[0].hand, hand)
        self.assertEqual([p["name"] for p in game.undo_stack[-1]["players"]], ["Cara", "Bob"])

    def test_cross_session_import_preserves_original_and_updates_resume(self):
        path = self.store.folder(self.first) / "games" / "named.json"
        save_session(create_game(self.first.game_settings()), path, client_state={"session_id": self.first.id})
        original = path.read_bytes()
        menu = object.__new__(MainMenu)
        menu.seating, menu.store, menu.root = self.second, self.store, None
        with (patch("portable_deck.app.mainmenu.messagebox.askyesno", return_value=True) as warn,
              patch("portable_deck.app.mainmenu.PlayerMappingDialog") as mapping,
              patch("portable_deck.app.mainmenu.GameGUI"),
              patch.object(menu, "clear_window")):
            mapping.return_value.result = ["Cara", "Bob"]
            menu.open_saved_game(path)
            warn.assert_called_once()
            self.assertEqual(path.read_bytes(), original)
            game, _, origin = load_game_with_origin(Game, menu.latest_game)
            self.assertEqual(origin, self.second.id)
            self.assertEqual([p.name for p in game.players], ["Cara", "Bob"])
            self.assertFalse(hasattr(game, "named_save_path"))
            self.assertFalse((path.parent / "last_session.json").exists())
            menu.resume_game()
            mapping.assert_called_once()

    def test_preset_rules_and_exact_player_count(self):
        path = self.root / "preset.json"
        save_preset(path, self.first.game_settings(), rules="Deal clockwise.")
        loaded = load_preset(path, use_saved_count=True)
        self.assertEqual(loaded.settings["num_players"], 2)
        self.assertEqual(loaded.rules, "Deal clockwise.")
        loaded = load_preset(path, session_players=self.second.players)
        self.assertEqual(loaded.settings["player_names"], ["Bob", "Cara"])
        with self.assertRaisesRegex(ValueError, "requires 2 players"):
            load_preset(path, session_players=("Alice",))
