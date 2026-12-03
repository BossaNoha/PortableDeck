import json
import subprocess
import sys
import tempfile
import unittest
from dataclasses import FrozenInstanceError
from pathlib import Path
from unittest.mock import Mock, patch

from portable_deck.app.deckcheck import check_deck
from portable_deck.app.newgame import create_game
from portable_deck.app.settingswindow import SettingsWindow


class DeckCheckTests(unittest.TestCase):
    def deck(self, folder):
        path = Path(folder) / "deck.json"
        path.write_text(json.dumps({"types": ["Test"], "cards": [[1, 1, 2, 3]]}), encoding="utf-8")
        return path

    def test_capacity_and_new_game_agree_without_shuffling_during_check(self):
        with tempfile.TemporaryDirectory() as folder:
            path = self.deck(folder)
            for players, hand, sufficient in ((2, 2, True), (2, 3, False), (20, 0, True)):
                with self.subTest(players=players, hand=hand):
                    with patch("portable_deck.core.deck.Deck.shuffle", side_effect=AssertionError("Check shuffled")):
                        result = check_deck(path, players, hand)
                    self.assertEqual((result.available, result.required, result.sufficient),
                                     (4, players * hand, sufficient))
                    with self.assertRaises(FrozenInstanceError):
                        result.available = 0
                    values = {"deck_path": str(path), "num_players": players, "cards_per_player": hand}
                    if sufficient:
                        game = create_game(values)
                        self.assertEqual([len(player.hand) for player in game.players], [hand] * players)
                    else:
                        with self.assertRaises(ValueError):
                            create_game(values)

    def test_configured_capacity_agrees_with_start_and_does_not_shuffle(self):
        independent = dict(id="own", name="Own", owner=None, count=8, mode="independent",
                           definition={"types": ["Other"], "cards": [list(range(8))]})
        split = dict(id="split", name="Split", owner=None, count=3)
        cases = [
            (dict(enable_draw_pile_setup=True, draw_pile_setup=[independent],
                  deal_starting_hands_from_piles=True, initial_hand_sources=["own", "own"]), 3, 0, True),
            (dict(enable_draw_pile_setup=True, draw_pile_setup=[split]), 1, 5, False),
            (dict(enable_draw_pile_setup=True, draw_pile_setup=[split, independent],
                  deal_starting_hands_from_piles=True, initial_hand_sources=["own", "main"]), 1, 4, True),
            (dict(enable_draw_pile_setup=True, draw_pile_setup=[split],
                  deal_starting_hands_from_piles=True, initial_hand_sources=["split", "main"]), 2, 5, False),
            (dict(enable_draw_pile_setup=False, draw_pile_setup=[split, independent]), 2, 4, True),
        ]
        with tempfile.TemporaryDirectory() as folder:
            path = self.deck(folder)
            for settings, hand, required, sufficient in cases:
                with self.subTest(settings=settings), patch("portable_deck.core.drawpile.DrawPile.shuffle", side_effect=AssertionError("Check shuffled")):
                    before = json.dumps(settings, sort_keys=True)
                    result = check_deck(path, 2, hand, settings)
                    self.assertEqual((result.available, result.required, result.sufficient), (4, required, sufficient))
                    self.assertEqual(json.dumps(settings, sort_keys=True), before)
                values = dict(deck_path=str(path), num_players=2, cards_per_player=hand, **settings)
                if sufficient:
                    self.assertEqual([len(p.hand) for p in create_game(values).players], [hand, hand])
                else:
                    with self.assertRaises(ValueError): create_game(values)

    def test_invalid_hand_sources_and_shared_demand_fail_check_and_start(self):
        split = dict(id="split", name="Split", owner=None, count=3)
        with tempfile.TemporaryDirectory() as folder:
            path = self.deck(folder)
            for entries, sources in (([split], ["split", "split"]),
                                     ([split], ["unknown", "main"]),
                                     ([dict(split, owner=1)], ["split", "main"]),
                                     ([split], ["main"])):
                settings = dict(enable_draw_pile_setup=True, draw_pile_setup=entries,
                                deal_starting_hands_from_piles=True, initial_hand_sources=sources)
                with self.subTest(settings=settings):
                    with self.assertRaises(ValueError): check_deck(path, 2, 2, settings)
                    with self.assertRaises(ValueError):
                        create_game(dict(deck_path=str(path), num_players=2, cards_per_player=2, **settings))

    def test_gui_check_reads_unsaved_pile_settings(self):
        variable = lambda value: Mock(get=Mock(return_value=str(value)))
        with tempfile.TemporaryDirectory() as folder:
            path = self.deck(folder)
            panel = Mock()
            panel.values.return_value = dict(enable_draw_pile_setup=True,
                draw_pile_setup=[dict(id="own", name="Own", owner=None, count=8, mode="independent",
                                     definition={"types": ["Other"], "cards": [list(range(8))]})],
                deal_starting_hands_from_piles=True, initial_hand_sources=["own", "own"])
            with patch("portable_deck.app.settingswindow.messagebox.showinfo") as info:
                SettingsWindow.check_deck(Mock(root=None), variable(path), variable(2), variable(3), panel)
                panel.values.assert_called_once()
                self.assertIn("requires 0 from main", info.call_args.args[1])
            panel.values.side_effect = ValueError("Choose a card set")
            with patch("portable_deck.app.settingswindow.messagebox.showerror") as error:
                SettingsWindow.check_deck(Mock(root=None), variable(path), variable(2), variable(3), panel)
                self.assertIn("Choose a card set", error.call_args.args[1])

    def test_invalid_counts_paths_and_decks_are_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            path = self.deck(folder)
            for players, hand in ((0, 1), (21, 0), (True, 1), (2.0, 1), ("2", 1),
                                  (2, -1), (2, True), (2, 1.0), (2, "1")):
                with self.subTest(players=players, hand=hand):
                    with self.assertRaises(ValueError):
                        check_deck(path, players, hand)
                    with self.assertRaises(ValueError):
                        create_game({"deck_path": str(path), "num_players": players, "cards_per_player": hand})
            with self.assertRaises(ValueError):
                check_deck("", 2, 1)
            with self.assertRaises(OSError):
                check_deck(Path(folder) / "missing.json", 2, 1)
            path.write_text("broken", encoding="utf-8")
            with self.assertRaises(ValueError):
                check_deck(path, 2, 1)

    def test_gui_displays_success_capacity_warning_or_validation_error(self):
        with tempfile.TemporaryDirectory() as folder:
            path = self.deck(folder)
            for players, hand, kind in ((2, 2, "info"), (2, 3, "warning"), (21, 0, "error"), (2, "x", "error")):
                with self.subTest(players=players, hand=hand):
                    window = Mock(root=None)
                    variable = lambda value: Mock(get=Mock(return_value=str(value)))
                    with patch("portable_deck.app.settingswindow.messagebox.showinfo") as info, patch(
                            "portable_deck.app.settingswindow.messagebox.showwarning") as warning, patch(
                            "portable_deck.app.settingswindow.messagebox.showerror") as error:
                        SettingsWindow.check_deck(window, variable(path), variable(players), variable(hand))
                    self.assertEqual(info.call_count, int(kind == "info"))
                    self.assertEqual(warning.call_count, int(kind == "warning"))
                    self.assertEqual(error.call_count, int(kind == "error"))

    def test_project_relative_deck_check_works_without_tkinter(self):
        script = ("import sys; from portable_deck.app.deckcheck import check_deck; "
                  "result=check_deck('decks/demodeck.json',2,3); "
                  "assert result.available==52 and result.required==6 and result.sufficient; "
                  "assert 'tkinter' not in sys.modules")
        result = subprocess.run([sys.executable, "-B", "-c", script],
                                cwd=Path(__file__).resolve().parents[2], capture_output=True,
                                text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
