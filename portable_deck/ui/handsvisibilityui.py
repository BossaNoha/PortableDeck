"""Read-only hand viewer respecting current-player permissions."""
import tkinter as tk
from .cardart import set_card_art
from .contentscrollarea import ContentScrollArea
from ..core.playersessionview import build_player_session_view

def show_visible_hands(gui):
    game = gui.game
    view = build_player_session_view(game, game.current_player_index).hands
    dialog = tk.Toplevel(gui.root)
    dialog.title(f"Visible hands — {view.viewer_name}")
    dialog.transient(gui.root)
    dialog.grab_set()
    area = ContentScrollArea(dialog, width=500)
    area.pack(fill="both", expand=True)
    for hand in view.hands:
        if not hand.visible:
            continue
        frame = tk.LabelFrame(area.contents, text=hand.name, padx=10, pady=6)
        frame.pack(fill="x", padx=8, pady=4)
        if not hand.cards:
            tk.Label(frame, text="No cards").pack(anchor="w")
        for slot in hand.cards:
            card = tk.Label(frame, text=slot.card or "Hidden card", justify="left")
            set_card_art(card, slot.artwork)
            card.pack(anchor="w")
    tk.Button(dialog, text="Close", command=dialog.destroy).pack(anchor="e", padx=10, pady=8)
    dialog.geometry(f"520x{min(500, dialog.winfo_screenheight() - 100)}")
