import tkinter as tk
import unittest
from unittest.mock import patch

from portable_deck.ui.guibase import GameGUI
from tests.cards.test_tableobjects import table_game


class GeometryGUITests(unittest.TestCase):
    def test_geometry_controls_render_on_live_tk_canvas(self):
        try:
            root = tk.Tk()
        except tk.TclError as error:
            self.skipTest(f"Tk display unavailable: {error}")
        self.addCleanup(root.destroy)
        game = table_game()
        for _ in range(2):
            self.assertTrue(game.session.execute("play_card", card_index=0).success)
        gui = GameGUI(root, game)
        root.update()
        parent = gui.options_menu
        index = next(i for i in range(parent.index("end") + 1)
                     if parent.type(i) == "cascade" and parent.entrycget(i, "label") == "Cards and reactions")
        menu = root.nametowidget(parent.entrycget(index, "menu"))

        with patch("portable_deck.ui.tableobjectsui.simpledialog.askstring") as ask, \
                patch("portable_deck.ui.tableobjectsui.messagebox") as message:
            def invoke(label, value):
                ask.return_value = value
                index = next(i for i in range(menu.index("end") + 1)
                             if menu.entrycget(i, "label") == label)
                menu.invoke(index)
                root.update()
                message.showwarning.assert_not_called()

            invoke("rotate-card", "1 90")
            canvas = gui.table_frame.geometry_board.canvas
            first_face, label = canvas.find_withtag("card_0")
            x1, y1, x2, y2 = canvas.coords(first_face)
            self.assertEqual((x2 - x1, y2 - y1), (140, 100))
            self.assertEqual(float(canvas.itemcget(label, "angle")), 270)
            invoke("rotate-card", "1 0")
            invoke("place-card", "2 -110 0 2")
            canvas = gui.table_frame.geometry_board.canvas
            upper = canvas.find_withtag("card_1")[0]
            x1, y1, x2, y2 = canvas.coords(upper)
            x, y = round((x1 + x2) / 2 - 20), round((y1 + y2) / 2)
            canvas.event_generate("<Motion>", x=x, y=y)
            canvas.event_generate("<ButtonPress-1>", x=x, y=y)
            canvas.event_generate("<ButtonRelease-1>", x=x, y=y)
            root.update()
            self.assertEqual(gui.table_frame.selected_index, 1)
            invoke("card-part", "1 W 0 0 30 50")
            invoke("card-part", "1 E 70 0 30 50")
            invoke("active-part", "1 top")
            self.assertTrue(gui.table_frame.geometry_board.canvas.find_withtag("inactive_region"))
            invoke("splay-pile", "left 1,2")
            canvas = gui.table_frame.geometry_board.canvas
            labels = [canvas.itemcget(item, "text") for item in canvas.find_withtag("card_0")
                      if canvas.type(item) == "text"]
            self.assertIn("W", labels)
            self.assertNotIn("E", labels)
            invoke("visible-parts", "1")
            self.assertIn("1 visible active part(s) (W)", message.showinfo.call_args.args[1])
            invoke("relate", "1 2 link blocked")
            invoke("spatial-relations", "")
            self.assertIn("#1 -> #2: link (blocked)", message.showinfo.call_args.args[1])
            self.assertIn("Splayed pile 1,2 left.", gui.log_text.get("1.0", "end"))
