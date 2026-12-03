import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from portable_deck.app.settings import DEFAULT_SETTINGS
from portable_deck.app.settingsapplication import SettingsWriteError, apply_settings, prepare_settings, restore_default_settings
from portable_deck.app.settingswindow import SettingsWindow


class SettingsApplicationTests(unittest.TestCase):
    def test_restore_validates_and_persists_saved_defaults_with_their_metadata(self):
        defaults = copy.deepcopy(DEFAULT_SETTINGS)
        defaults.update(num_players=2, cards_per_player=2, configuration_name="Default",
                        configuration_baseline={"cards_per_player": 2})
        before = copy.deepcopy(defaults)
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "defaults.json"
            target = Path(folder) / "settings.json"
            source.write_text(json.dumps(defaults), encoding="utf-8")
            with patch("portable_deck.app.settings.DEFAULT_CONFIG_PATH", str(source)), patch(
                    "portable_deck.app.settings.CONFIG_PATH", str(target)), patch(
                    "portable_deck.app.settings.CONFIG_DIR", folder):
                restored = restore_default_settings()
            self.assertEqual(restored["cards_per_player"], 2)
            self.assertEqual(restored["configuration_name"], "Default")
            self.assertEqual(json.loads(target.read_text(encoding="utf-8")), restored)
            restored["configuration_baseline"]["cards_per_player"] = 9
            self.assertEqual(json.loads(source.read_text(encoding="utf-8")), before)

    def test_restore_preserves_missing_default_fallback_and_rejects_invalid_defaults(self):
        with tempfile.TemporaryDirectory() as folder, patch(
                "portable_deck.app.settings.DEFAULT_CONFIG_PATH", str(Path(folder) / "missing.json")), patch(
                "portable_deck.app.settingsapplication.save_settings") as save:
            restored = restore_default_settings()
            self.assertEqual(restored, prepare_settings(DEFAULT_SETTINGS, DEFAULT_SETTINGS))
            save.assert_called_once_with(restored)
        with patch("portable_deck.app.settingsapplication.load_default_settings", return_value={"num_players": 0}), patch(
                "portable_deck.app.settingsapplication.save_settings") as save:
            with self.assertRaises(ValueError):
                restore_default_settings()
            save.assert_not_called()

    def test_gui_restore_cancellation_and_read_error_preserve_form(self):
        for failure in (None, OSError("Read failed"), ValueError("Invalid defaults")):
            with self.subTest(failure=failure):
                window = SettingsWindow(SimpleNamespace(root=None), self.current(), Mock(), Mock())
                window.show_settings = Mock()
                with patch("portable_deck.app.settingswindow.messagebox.askyesno", return_value=failure is not None), patch(
                        "portable_deck.app.settingswindow.load_default_settings", side_effect=failure) as restore, patch(
                        "portable_deck.app.settingswindow.messagebox.showerror") as error:
                    window.restore_defaults()
                self.assertEqual(window.settings, self.current())
                window.show_settings.assert_not_called()
                window.on_save.assert_not_called()
                self.assertEqual(error.call_count, int(failure is not None))
                if failure is None:
                    restore.assert_not_called()

    def test_gui_restore_updates_form_and_keeps_session_roster(self):
        from portable_deck.app.seating import Seating
        seating = Seating.create("Friday", ["Alice", "Bob"], self.current())
        window = SettingsWindow(SimpleNamespace(root=None), {**self.current(), "autosave_count": 17},
                                Mock(), Mock(), session=seating)
        window.show_settings = Mock()
        with patch("portable_deck.app.settingswindow.messagebox.askyesno", return_value=True), patch(
                "portable_deck.app.settingswindow.load_default_settings", return_value=DEFAULT_SETTINGS):
            window.restore_defaults()
        self.assertEqual(window.settings, seating.game_settings({**DEFAULT_SETTINGS, "autosave_count": 17}))
        window.on_save.assert_not_called()
        window.show_settings.assert_called_once()

    def current(self):
        current = copy.deepcopy(DEFAULT_SETTINGS)
        current.update(configuration_name="Friday", configuration_baseline={"cards_per_player": 2})
        return current

    def test_apply_validates_copies_metadata_and_persists_without_starting_game(self):
        values = {"num_players": 2, "cards_per_player": 3, "enable_undo": True}
        current = self.current()
        before = copy.deepcopy(current)
        with tempfile.TemporaryDirectory() as folder, patch(
                "portable_deck.app.settings.CONFIG_DIR", folder), patch(
                "portable_deck.app.settings.CONFIG_PATH", str(Path(folder) / "settings.json")), patch(
                "portable_deck.core.game.Game.start", side_effect=AssertionError("Settings started a game")):
            prepared = prepare_settings(values, current)
            self.assertEqual(list(Path(folder).iterdir()), [])
            result = apply_settings(values, current)
            self.assertEqual(result, prepared)
            self.assertEqual(json.loads((Path(folder) / "settings.json").read_text()), result)
        self.assertEqual(result["configuration_name"], "Friday")
        result["configuration_baseline"]["cards_per_player"] = 9
        self.assertEqual(current, before)
        self.assertEqual(values, {"num_players": 2, "cards_per_player": 3, "enable_undo": True})

    def test_validation_and_write_failure_leave_inputs_unchanged(self):
        current = self.current()
        before = copy.deepcopy(current)
        with patch("portable_deck.app.settingsapplication.save_settings") as save:
            with self.assertRaises(ValueError):
                apply_settings({"num_players": 0}, current)
            save.assert_not_called()
        with patch("portable_deck.app.settingsapplication.save_settings", side_effect=OSError("Denied")):
            with self.assertRaises(SettingsWriteError) as error:
                apply_settings({"num_players": 2}, current)
            self.assertEqual(str(error.exception), "Denied")
        self.assertEqual(current, before)

    def submit(self, window, balance=100):
        var = lambda value: SimpleNamespace(get=lambda: value)
        window.save_form(var("2"), var("3"), var("decks/demodeck.json"), var(False), [],
                         SimpleNamespace(values=lambda: {"starting_balance": balance}))

    def test_gui_submits_validated_settings_with_session_roster(self):
        from portable_deck.app.seating import Seating
        seating = Seating.create("Friday", ["Alice", "Bob", "Cara"], self.current())
        window = SettingsWindow(SimpleNamespace(root=None), {**self.current(), "enable_undo": True},
                                Mock(), Mock(), session=seating, rules="Deal clockwise.")
        self.submit(window)
        prepared, rules = window.on_save.call_args.args
        self.assertEqual(prepared["configuration_name"], "Friday")
        self.assertEqual(prepared["cards_per_player"], 3)
        self.assertTrue(prepared["enable_undo"])
        self.assertEqual(prepared["num_players"], 3)
        self.assertEqual(prepared["player_names"], ["Alice", "Bob", "Cara"])
        self.assertEqual(rules, "Deal clockwise.")

    def test_gui_validation_failure_preserves_form_without_submitting(self):
        window = SettingsWindow(SimpleNamespace(root=None), self.current(), Mock(), Mock())
        with patch("portable_deck.app.settingswindow.messagebox.showerror") as error:
            self.submit(window, balance=-1)
        self.assertEqual(error.call_args.args[0], "Invalid settings")
        self.assertEqual(window.settings, self.current())
        window.on_save.assert_not_called()

    def test_application_service_works_without_tkinter(self):
        with tempfile.TemporaryDirectory() as folder:
            script = ("import sys; from portable_deck.app import settings; "
                      "from portable_deck.app.settingsapplication import apply_settings; "
                      "settings.CONFIG_DIR=sys.argv[1]; settings.CONFIG_PATH=sys.argv[2]; "
                      "result=apply_settings({'num_players':2},{}); "
                      "assert result['num_players']==2; assert 'tkinter' not in sys.modules")
            result = subprocess.run([sys.executable, "-B", "-c", script, folder,
                                     str(Path(folder) / "settings.json")],
                                    cwd=Path(__file__).resolve().parents[2], capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stderr)
