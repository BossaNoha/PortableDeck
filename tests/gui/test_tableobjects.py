import tkinter as tk
import unittest
from unittest.mock import patch

from portable_deck.ui.guibase import GameGUI
from tests.cards.test_tableobjects import table_game


class TableObjectsGUITests(unittest.TestCase):
    def test_real_tk_menu_renders_cards_and_drives_reactions(self):
        try:
            root = tk.Tk()
        except tk.TclError as error:
            self.skipTest(f"Tk display unavailable: {error}")
        self.addCleanup(root.destroy)
        game = table_game()
        original = game.players[0].hand[0].instance_id
        gui = GameGUI(root, game, confirm_next_turn=True)
        gui.refresh_session_panels()
        root.update()
        self.assertTrue(gui.hand_frame.card_buttons[0].cget("image"))
        self.assertTrue(game.session.execute("play_face_down", card_index=0).success)
        gui.refresh_session_panels()
        root.update()
        hidden = gui.table_frame.card_buttons[0]
        self.assertTrue(hidden.cget("image"))
        self.assertNotIn("Sun", hidden.cget("text"))
        self.assertTrue(game.session.execute("flip_table_card", card_index=0).success)
        self.assertTrue(game.session.execute("play_card", card_index=0).success)
        gui.refresh_session_panels()

        parent = gui.options_menu
        index = next(i for i in range(parent.index("end") + 1)
                     if parent.type(i) == "cascade" and parent.entrycget(i, "label") == "Cards and reactions")
        menu = root.nametowidget(parent.entrycget(index, "menu"))

        with patch("portable_deck.ui.tableobjectsui.simpledialog.askstring") as ask,                 patch("portable_deck.ui.tableobjectsui.messagebox") as message:
            def invoke(label, value=None):
                ask.return_value = value
                index = next(i for i in range(menu.index("end") + 1)
                             if menu.entrycget(i, "label") == label)
                menu.invoke(index)
                root.update()
                message.showwarning.assert_not_called()

            for label, value in (("add-face", "1 Moon"), ("set-face", "1 Moon"),
                                 ("card-status", "1 exhausted"), ("card-marker", "1 Shield add"),
                                 ("card-counter", "1 Damage 2"), ("attach-card", "2 1"),
                                 ("attach-token", "1 Energy"), ("card-control", "1 2"),
                                 ("create-token", "Spark"), ("copy-card", "1"),
                                 ("remove-object", "3"), ("remove-object", "2"),
                                 ("queue-effect", "Pause 1")):
                invoke(label, value)
            self.assertEqual(original, game.table_cards[0]["card"].instance_id)
            self.assertIn("Moon", gui.table_frame.card_buttons[0].cget("text"))
            self.assertIn("Damage=2", gui.table_frame.card_buttons[0].cget("text"))
            self.assertIn("Energy", gui.table_frame.card_buttons[0].cget("text"))
            invoke("effects")
            self.assertIn("Pause", message.showinfo.call_args.args[1])
            invoke("react-as", "2")
            self.assertTrue(gui.turn_handoff.visible)
            gui.turn_handoff.ready.invoke()
            root.update()
            self.assertEqual(game.current_player_index, 1)
            invoke("finish-effect", "1 resolve")
            invoke("return-reaction")
            self.assertTrue(gui.turn_handoff.visible)
            gui.turn_handoff.ready.invoke()
            root.update()
            self.assertEqual(game.current_player_index, 0)
            self.assertFalse(game.reaction_queue)
            self.assertIn("Resolved effect", gui.log_text.get("1.0", "end"))
