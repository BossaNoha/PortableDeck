import tkinter as tk
import unittest
from unittest.mock import patch

from portable_deck.ui.guibase import GameGUI
from tests.cards.test_groupchoices import group_game


class GroupChoiceGUITests(unittest.TestCase):
    def test_group_menu_drives_all_rounds_and_private_handoffs(self):
        try:
            root = tk.Tk()
        except tk.TclError as error:
            self.skipTest(f"Tk display unavailable: {error}")
        self.addCleanup(root.destroy)
        game = group_game()
        gui = GameGUI(root, game, confirm_next_turn=True)
        root.update()
        parent = gui.options_menu
        index = next(i for i in range(parent.index("end") + 1)
                     if parent.type(i) == "cascade" and parent.entrycget(i, "label") == "Group choices")
        menu = root.nametowidget(parent.entrycget(index, "menu"))

        def invoke(label, answer=None):
            ask.return_value = answer
            index = next(i for i in range(menu.index("end") + 1)
                         if menu.entrycget(i, "label").startswith(label))
            menu.invoke(index)
            root.update()

        def log():
            return gui.log_text.get("1.0", "end")

        def collect(label, answer):
            for _ in range(3):
                invoke(label, answer)
                gui.next_turn()
                self.assertTrue(gui.turn_handoff.visible)
                gui.turn_handoff.ready.invoke()
                root.update()
                self.assertFalse(gui.turn_handoff.visible)

        with patch("portable_deck.ui.secretsui.simpledialog.askstring") as ask,                 patch("portable_deck.ui.secretsui.messagebox") as message:
            message.askokcancel.return_value = True
            invoke("Open anonymous submissions")
            collect("Submit one anonymous card", "1")
            self.assertNotIn("Hand1-A", log())
            self.assertEqual(ask.call_args.kwargs["show"], "*")
            invoke("Reveal group")
            self.assertIn("Hand1-A", log())
            self.assertNotIn("was submitted by", log())
            invoke("Close the group round")

            invoke("Open anonymous multi-card responses", "2")
            collect("Submit an ordered anonymous response", "2 1")
            self.assertNotIn("Hand2-C", log())
            invoke("Reveal group")
            self.assertIn("Hand2-C, Hand2-B", log())
            invoke("Name a winning response", "1")
            self.assertIn("Winning response 1 was submitted by Player", log())
            invoke("Close the group round")

            invoke("Open a secret ballot", "number summary")
            collect("Cast a sealed vote", "731")
            self.assertNotIn("731", log())
            invoke("Reveal group")
            self.assertIn("Ballot totals: 731: 3", log())
            invoke("Close the group round")

            for seat, player in enumerate(game.players, 1):
                player.hand[:] = [f"Pick{seat}", f"Keep{seat}"]
            gui.refresh_session_panels()
            invoke("Open a joint table selection", "1")
            collect("Lock cards for the joint table reveal", "1")
            self.assertFalse(game.table_cards)
            self.assertNotIn("Pick1", log())
            invoke("Reveal group")
            self.assertEqual([card["card"] for card in game.table_cards], ["Pick1", "Pick2", "Pick3"])
            self.assertIn("Player1: Pick1", log())
            invoke("Close the group round")
            invoke("Pass all remaining hands", "left")
            self.assertEqual([player.hand for player in game.players], [["Keep3"], ["Keep1"], ["Keep2"]])
            invoke("Pass all remaining hands", "right")
            self.assertEqual([player.hand for player in game.players], [["Keep1"], ["Keep2"], ["Keep3"]])

            invoke("Open joint phase selection", "1")
            invoke("View your private phase set", "1")
            self.assertEqual(message.showinfo.call_args.args[1], "1. Phase1-A\n2. Phase1-B")
            collect("Lock phases from your private set", "1 2")
            self.assertNotIn("Phase1-B", log())
            invoke("Reveal group")
            self.assertIn("Player1: Phase1-B", log())
            invoke("Close the group round")
            self.assertEqual(game.personal_piles[0][0], ["Phase1-A", "Phase1-B"])
            self.assertEqual(game.players[0].hand, ["Keep1"])
            self.assertEqual(len(game.table_cards), 3)
            message.showwarning.assert_not_called()
