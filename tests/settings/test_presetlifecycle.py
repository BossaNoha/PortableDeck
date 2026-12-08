import copy
import json
import tempfile
import unittest
from pathlib import Path

from portable_deck.app.configurationinfo import configuration_info
from portable_deck.app.newgame import create_game
from portable_deck.app.settings import DEFAULT_SETTINGS
from portable_deck.app.settingspresets import load_preset, save_preset


class PresetLifecycleTests(unittest.TestCase):
    def test_player_range_round_trips_and_accepts_both_session_boundaries(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "Friday.json"
            save_preset(path, {"num_players": 4}, player_range=(3, 5))
            self.assertNotIn("num_players", json.loads(path.read_text(encoding="utf-8")))
            preset = load_preset(path, use_saved_count=True)
            self.assertEqual(preset.player_range, (3, 5))
            self.assertEqual(preset.settings["num_players"], 5)
            for count in (3, 5):
                names = [f"Guest {index}" for index in range(count)]
                loaded = load_preset(path, session_players=names)
                self.assertEqual(loaded.settings["num_players"], count)
                self.assertEqual(loaded.settings["player_names"], names)
            for count in (2, 6):
                with self.assertRaisesRegex(ValueError, "allows 3 to 5 players"):
                    load_preset(path, session_players=["Guest"] * count)

    def test_invalid_player_range_cannot_be_saved(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "Friday.json"
            for bounds in ((4, 2), (0, 5), (1, 21)):
                with self.subTest(bounds=bounds), self.assertRaises(ValueError):
                    save_preset(path, {"num_players": 3}, player_range=bounds)
            self.assertFalse(path.exists())

    def test_legacy_player_count_becomes_equal_limits_in_editor(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "Friday.json"
            save_preset(path, {"num_players": 4})
            data = json.loads(path.read_text(encoding="utf-8"))
            del data["min_players"], data["max_players"]
            data["num_players"] = 4
            path.write_text(json.dumps(data), encoding="utf-8")
            preset = load_preset(path, use_saved_count=True)
            self.assertEqual(preset.player_range, (4, 4))
            self.assertEqual(preset.settings["num_players"], 4)

    def test_saved_legacy_preset_current_preferences_and_new_game_metadata(self):
        settings = copy.deepcopy(DEFAULT_SETTINGS)
        settings.update(num_players=2, cards_per_player=2, enable_score_counter=True,
                        enable_undo=True, autosave_count=12)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "Friday.json"
            saved = save_preset(path, settings)
            self.assertEqual(configuration_info(saved), {"name": "Friday", "modified": False})
            current = copy.deepcopy(saved)
            current.update(num_players=4, cards_per_player=1, enable_score_counter=False,
                           enable_undo=False, autosave_count=7)
            before = copy.deepcopy(current)
            loaded = load_preset(path, current)
            self.assertEqual(loaded.notices, ())
            self.assertEqual(loaded.settings["num_players"], 4)
            self.assertEqual(loaded.settings["autosave_count"], 7)
            self.assertFalse(loaded.settings["enable_undo"])
            self.assertEqual(loaded.settings["cards_per_player"], 2)
            self.assertTrue(loaded.settings["enable_score_counter"])
            legacy = json.loads(path.read_text(encoding="utf-8"))
            del legacy["settings"]["enable_table"]
            legacy["settings"]["future_rule"] = True
            path.write_text(json.dumps(legacy), encoding="utf-8")
            loaded = load_preset(path, current)
            self.assertTrue(loaded.notices)
            self.assertIn("enable_table", loaded.compatibility.missing)
            self.assertIn("future_rule", loaded.compatibility.unknown)
            self.assertEqual(current, before)
            game = create_game(loaded.settings)
            self.assertEqual([len(player.hand) for player in game.players], [2] * 4)
            self.assertTrue(game.score_enabled)
            self.assertFalse(game.enable_undo)
            self.assertEqual(game.configuration_info, {"name": "Friday", "modified": False})
            loaded.settings["cards_per_player"] = 3
            changed = create_game(loaded.settings)
            self.assertEqual([len(player.hand) for player in changed.players], [3] * 4)
            self.assertEqual(changed.configuration_info, {"name": "Friday", "modified": True})
