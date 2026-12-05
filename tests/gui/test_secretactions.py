import tkinter as tk
import unittest
from unittest.mock import patch

from portable_deck.ui.guibase import GameGUI
from tests.cards.test_secretactions import secret_game


class SecretActionGUITests(unittest.TestCase):
    def test_hidden_zone_widgets_and_secret_menu_actions(self):
        try:
            root = tk.Tk()
        except tk.TclError as error:
            self.skipTest(f"Tk display unavailable: {error}")
        self.addCleanup(root.destroy)
        game = secret_game()
        gui = GameGUI(root, game)
        root.update()
        parent = gui.options_menu
        index = next(i for i in range(parent.index("end") + 1)
                     if parent.type(i) == "cascade" and parent.entrycget(i, "label") == "Secret actions")
        menu = root.nametowidget(parent.entrycget(index, "menu"))

        def invoke(label):
            index = next(i for i in range(menu.index("end") + 1)
                         if menu.entrycget(i, "label").startswith(label))
            menu.invoke(index)
            root.update()

        def entries():
            return [value for frame in gui.personal_piles_ui.contents.winfo_children()
                    for child in frame.winfo_children() if isinstance(child, tk.Listbox)
                    for value in child.get(0, "end")]

        self.assertIn("Face down (top)", entries())
        self.assertNotIn("PrivateCode (top)", entries())
        with patch("portable_deck.ui.secretsui.simpledialog.askstring") as ask, \
                patch("portable_deck.ui.secretsui.messagebox") as message:
            ask.return_value = "t:1"
            invoke("Peek")
            self.assertEqual(message.showinfo.call_args.args[1], "TableSecret")
            ask.return_value = "t:1 p:1:1:1"
            invoke("Swap")
            self.assertEqual(game.table_cards[0]["card"], "ReserveSecret")
            message.askyesnocancel.return_value = False
            invoke("Make a private")
            self.assertEqual(game.table_cards[0]["card"], "ReserveSecret")
            message.askyesnocancel.return_value = True
            invoke("Make a private")
            self.assertEqual(game.table_cards[0]["card"], "TableSecret")
            ask.return_value = "1 14"
            invoke("Privately place")
            self.assertEqual(game.deck.flat_deck[13], "HandSecret")
            ask.return_value = "1"
            invoke("Set aside")
            self.assertEqual(game.secret_archive, ["ArchiveSecret"])
            message.askokcancel.return_value = True
            invoke("Shuffle the archive")
            self.assertFalse(game.secret_archive)
            self.assertIn("ArchiveSecret", game.deck.flat_deck)
            invoke("Read your initial")
            self.assertIn("Ally", message.showinfo.call_args.args[1])
            message.showwarning.assert_not_called()
        self.assertNotIn("Secret", gui.log_text.get("1.0", "end"))
        self.assertTrue(game.session.execute("end_turn").success)
        gui.refresh_session_panels()
        self.assertIn("PrivateCode (top)", entries())
