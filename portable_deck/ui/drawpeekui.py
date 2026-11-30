"""Modal private draw-pile preview; contents never enter public UI/logs."""
import tkinter as tk
from tkinter import messagebox, simpledialog
from ..core.actionavailability import ActionContext, action_availability
from ..core.drawpiles import draw_pile_options
from ..core.selectionsnapshot import build_selection_snapshot


class DrawPeekUI:
    def __init__(self, gui):
        self.gui = gui
        self.window = None
        self.view = None

    def close(self):
        if self.window is not None and self.window.winfo_exists():
            self.window.destroy()
        self.window = None
        self.view = None

    def show(self):
        self.close()
        gui, game = self.gui, self.gui.game
        if getattr(getattr(gui, "turn_flow", None), "pending", False):
            return
        source = gui.draw_pile_id
        available = action_availability(game, "peek_draw_pile", ActionContext(draw_pile_id=source))
        if not available.allowed:
            messagebox.showwarning("Cannot peek", available.reason, parent=gui.root)
            return
        snapshot = build_selection_snapshot(game)
        pile = next(pile for pile in draw_pile_options(game) if pile.id == source)
        count = simpledialog.askinteger("Private draw-pile peek", f"How many top cards from {pile.name}?",
                                        parent=gui.root, minvalue=1, maxvalue=pile.card_count, initialvalue=1)
        if count is None:
            return
        current = build_selection_snapshot(game)
        if (current.session, current.owner) != (snapshot.session, snapshot.owner):
            messagebox.showwarning("Turn changed", "Reopen the peek dialog for the current player.", parent=gui.root)
            return
        result = gui.session.execute("peek_draw_pile", count=count, draw_pile_id=source)
        if not result.success:
            messagebox.showwarning("Cannot peek", result.message, parent=gui.root)
            return result
        self.view = result.value
        window = self.window = tk.Toplevel(gui.root)
        window.title("Private draw-pile peek")
        window.transient(gui.root)
        window.protocol("WM_DELETE_WINDOW", self.close)
        window.bind("<Escape>", lambda _: self.close())
        tk.Label(window, text=f"Private for {game.players[self.view.viewer].name} — {self.view.pile_name}",
                 padx=12, pady=8, wraplength=440, justify="left").pack(anchor="w")
        tk.Label(window, text="Top card first. Cards stay in the pile, in this order.",
                 wraplength=440, justify="left").pack(anchor="w", padx=12)
        frame = tk.Frame(window)
        frame.pack(fill="both", expand=True, padx=12, pady=8)
        scrollbar = tk.Scrollbar(frame)
        scrollbar.pack(side="right", fill="y")
        cards = tk.Listbox(frame, width=45, height=min(12, count), yscrollcommand=scrollbar.set)
        cards.pack(fill="both", expand=True)
        scrollbar.configure(command=cards.yview)
        for index, card in enumerate(self.view.cards, 1):
            cards.insert("end", f"{index}. {card}")
        tk.Button(window, text="Close private preview", command=self.close).pack(pady=(0, 10))
        window.grab_set()
        window.focus_set()
        return result
