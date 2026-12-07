import json
import shlex
import subprocess
import sys
import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from unittest.mock import patch

from portable_deck.app.sessionstorage import load_session, save_session
from portable_deck.core.game import Game
from portable_deck.ui.guibase import GameGUI
from tests.cards.test_tableobjects import table_game


ROOT = Path(__file__).resolve().parents[1]


def cli(*commands, options=()):
    script = "\n".join((*commands, "quit", ""))
    run = subprocess.run(
        [sys.executable, "-X", "utf8", "-m", "portable_deck.cli", "--json", *options],
        input=script, capture_output=True, encoding="utf-8", cwd=ROOT, timeout=30, check=True,
    )
    return [json.loads(line) for line in run.stdout.splitlines()][1:]


class RandomResourcesCampaignTests(unittest.TestCase):
    def test_cli_random_aids_and_resources(self):
        results = cli(
            'roll "Hit|Hit" 3', 'roll 6 2', 'roll 1',
            'bag-fill chaos "UniqueSecret"', 'bag-draw chaos return private', 'bags',
            'bag-draw chaos keep private', 'bag-draw chaos keep public', 'undo',
            'bag-draw chaos keep public',
            'resource-define energy 10 4 12', 'resource-define water 3 2',
            'resource-transfer energy stock 1 4', 'resource-transfer energy stock 1 1',
            'resource-transfer energy stock 2 7', 'resource-transfer energy 1 2 2',
            'resource-change water 1 1', 'resources',
        )
        self.assertEqual(results[0]["message"], "Rolled: Hit, Hit, Hit")
        faces = results[1]["message"].removeprefix("Rolled: ").split(", ")
        self.assertEqual(len(faces), 2)
        self.assertTrue(all(1 <= int(face) <= 6 for face in faces))
        self.assertFalse(results[2]["success"])
        private = [entry for entry in results if entry["type"] == "private"]
        self.assertEqual(private, [{"type": "private", "viewer": 0, "token": "UniqueSecret"}] * 2)
        draws = [entry for entry in results if entry.get("action") == "bag-draw"]
        self.assertNotIn("UniqueSecret", json.dumps(draws[:-1]))
        self.assertIn("empty", draws[2]["message"])
        self.assertIn("UniqueSecret", draws[-1]["message"])
        self.assertIn("1 token(s)", next(entry["message"] for entry in results if entry.get("action") == "bags"))
        transfers = [entry for entry in results if entry.get("action") == "resource-transfer"]
        self.assertEqual([entry["success"] for entry in transfers], [True, False, False, True])
        self.assertIn("energy: stock=6/12, Player1=2/4, Player2=2/4", results[-1]["message"])
        self.assertIn("water: stock=3, Player1=1/2", results[-1]["message"])

    def test_cli_campaign_survives_new_games_and_loads_a_revised_deck(self):
        with tempfile.TemporaryDirectory() as folder:
            campaign = shlex.quote(Path(folder, "campaign journal.json").as_posix())
            deck = Path(folder, "scenario.json")
            source = Path(folder, "revised.json")
            definition = {"types": ["Quest"], "cards": [[f"Artifact {i}" for i in range(10)]]}
            source.write_text(json.dumps(definition), encoding="utf-8")
            output = shlex.quote(deck.as_posix())
            commands = cli(
                f'campaign-create {campaign} "The Journey"',
                f'campaign-xp {campaign} Ada 3', f'campaign-xp {campaign} Ada -4',
                f"""campaign-story {campaign} gate '{{"open": true}}'""",
                f'campaign-deck {campaign} finale {shlex.quote(source.as_posix())}',
                f'campaign-export {campaign} finale {output}',
                f'campaign-export {campaign} finale {output}',
            )
            self.assertEqual([entry["success"] for entry in commands], [True, True, False, True, True, True, False])
            self.assertEqual(json.loads(deck.read_text(encoding="utf-8")), definition)
            show, view = cli(f'campaign-show {campaign}', 'show', options=("--deck", str(deck)))
            journal = json.loads(show["message"])
            self.assertEqual(journal["xp"], {"Ada": 3})
            self.assertEqual(journal["story"], {"gate": {"open": True}})
            self.assertEqual(journal["decks"], ["finale"])
            self.assertEqual(len(journal["log"]), 4)
            self.assertIn("of Quest", json.dumps(view))


class LiveTkRandomResourcesCampaignTests(unittest.TestCase):
    def test_menu_commands_log_and_persist_their_results(self):
        try:
            root = tk.Tk()
        except tk.TclError as error:
            self.skipTest(f"Tk display unavailable: {error}")
        self.addCleanup(root.destroy)
        game = table_game()
        gui = GameGUI(root, game)
        root.update()

        def menu_item(menu, label):
            return next(i for i in range(menu.index("end") + 1)
                        if menu.type(i) != "separator" and menu.entrycget(i, "label") == label)

        with tempfile.TemporaryDirectory() as folder, \
                patch("portable_deck.ui.tableobjectsui.simpledialog.askstring") as ask, \
                patch("portable_deck.ui.tableobjectsui.messagebox") as dialogs:
            def invoke(group, label, arguments=""):
                parent = gui.options_menu
                index = menu_item(parent, group)
                menu = root.nametowidget(parent.entrycget(index, "menu"))
                ask.return_value = arguments
                menu.invoke(menu_item(menu, label))
                root.update()
                dialogs.showwarning.assert_not_called()

            invoke("Random aids", "roll", '"Sword|Sword" 2')
            self.assertEqual(dialogs.showinfo.call_args.args[1], "Rolled: Sword, Sword")
            invoke("Random aids", "bag-fill", 'bag "HiddenGem"')
            invoke("Random aids", "bag-draw", "bag keep private")
            self.assertEqual(dialogs.showinfo.call_args.args[:2], ("Private token", "HiddenGem"))
            log = gui.log_text.get("1.0", "end")
            self.assertIn("Rolled: Sword, Sword", log)
            self.assertIn("Drew privately from bag.", log)
            self.assertNotIn("HiddenGem", log + json.dumps(game.history))
            invoke("Named resources", "resource-define", "mana 9 4 10")
            invoke("Named resources", "resource-transfer", "mana stock 1 4")
            invoke("Named resources", "resources")
            self.assertIn("stock=5/10", dialogs.showinfo.call_args.args[1])
            before_campaign = game.capture_undo_state()
            campaign = shlex.quote(Path(folder, "gui campaign.json").as_posix())
            exported = Path(folder, "next.json")
            invoke("Campaigns", "campaign-create", f'{campaign} Adventure')
            invoke("Campaigns", "campaign-xp", f'{campaign} Ada 2')
            invoke("Campaigns", "campaign-story", f'{campaign} complete true')
            invoke("Campaigns", "campaign-deck", f'{campaign} next')
            invoke("Campaigns", "campaign-export", f'{campaign} next {shlex.quote(exported.as_posix())}')
            invoke("Campaigns", "campaign-show", campaign)
            summary = json.loads(dialogs.showinfo.call_args.args[1])
            self.assertEqual(summary["xp"], {"Ada": 2})
            self.assertEqual(summary["story"], {"complete": True})
            self.assertEqual(json.loads(exported.read_text(encoding="utf-8")), game.deck.definition.to_data())
            self.assertEqual(game.capture_undo_state(), before_campaign)

            save = Path(folder, "session.json")
            save_session(game, save)
            restored = load_session(Game, save)
            self.assertEqual(restored.token_bags, {"bag": []})
            self.assertEqual(restored.named_resources["mana"]["balances"][0], 5)
            self.assertTrue(restored.session.undo_result().success)
            self.assertEqual(restored.named_resources["mana"]["balances"][0], 9)
            self.assertNotIn("HiddenGem", json.dumps(restored.history))
