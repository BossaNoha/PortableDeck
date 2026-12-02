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
        self.order = []
        self.cards_widget = None
        self.apply_button = None
        self.bottom_button = None
        self.total_count = 0

    def close(self):
        if self.window is not None and self.window.winfo_exists():
            self.window.destroy()
        self.window = None
        self.view = None
        self.order = []
        self.cards_widget = None
        self.apply_button = None
        self.bottom_button = None
        self.total_count = 0

    def show(self):
        self.close()
        gui, game = self.gui, self.gui.game
        if hasattr(gui, "search_ui"):
            gui.search_ui.close()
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
        self.total_count = next(pile.card_count for pile in draw_pile_options(game) if pile.id == source)
        window = self.window = tk.Toplevel(gui.root)
        window.title("Private draw-pile peek")
        window.transient(gui.root)
        window.protocol("WM_DELETE_WINDOW", self.close)
        window.bind("<Escape>", lambda _: self.close())
        tk.Label(window, text=f"Private for {game.players[self.view.viewer].name} — {self.view.pile_name}",
                 padx=12, pady=8, wraplength=440, justify="left").pack(anchor="w")
        instruction = ("Top card first. Your draft order applies only after confirmation."
                       if game.allow_reorder_draw_peek or game.allow_bottom_draw_peek else "Top card first. Cards stay in the pile, in this order.")
        tk.Label(window, text=instruction,
                 wraplength=440, justify="left").pack(anchor="w", padx=12)
        frame = tk.Frame(window)
        frame.pack(fill="both", expand=True, padx=12, pady=8)
        scrollbar = tk.Scrollbar(frame)
        scrollbar.pack(side="right", fill="y")
        cards = tk.Listbox(frame, width=45, height=min(12, count), yscrollcommand=scrollbar.set)
        cards.pack(fill="both", expand=True)
        scrollbar.configure(command=cards.yview)
        self.cards_widget = cards
        self.order = list(range(count))
        if game.allow_reorder_draw_peek and count > 1:
            controls = tk.Frame(window)
            controls.pack(fill="x", padx=12, pady=4)
            tk.Button(controls, text="Move up", command=lambda: self.move(-1)).pack(side="left")
            tk.Button(controls, text="Move down", command=lambda: self.move(1)).pack(side="left", padx=5)
            self.apply_button = tk.Button(controls, text="Apply top-card order", command=self.apply, state="disabled")
            self.apply_button.pack(side="right")
        if game.allow_bottom_draw_peek:
            self.bottom_button = tk.Button(window, text="Move previewed cards to bottom", command=lambda: self.apply("bottom"))
            self.bottom_button.pack(anchor="e", padx=12, pady=4)
        self.render_order()
        tk.Button(window, text="Close private preview", command=self.close).pack(pady=(0, 10))
        window.grab_set()
        window.focus_set()
        return result


    def render_order(self, selected=None):
        self.cards_widget.delete(0, "end")
        for position, original in enumerate(self.order, 1):
            self.cards_widget.insert("end", f"{position}. {self.view.cards[original]}")
        if selected is not None:
            self.cards_widget.selection_set(selected)
            self.cards_widget.see(selected)
        changed_order = self.order != list(range(len(self.order)))
        if self.apply_button is not None:
            self.apply_button.configure(state="normal" if changed_order else "disabled")
        if self.bottom_button is not None:
            self.bottom_button.configure(state="normal" if changed_order or len(self.order) < self.total_count else "disabled")

    def move(self, direction):
        selected = self.cards_widget.curselection()
        if not selected:
            return
        index = selected[0]
        target = index + direction
        if not 0 <= target < len(self.order):
            return
        self.order[index], self.order[target] = self.order[target], self.order[index]
        self.render_order(target)

    def apply(self, destination="top"):
        view, order = self.view, tuple(self.order)
        if view is None:
            return
        result = self.gui.run_action(lambda: self.gui.session.execute(
            "bottom_draw_peek" if destination == "bottom" else "reorder_draw_peek",
            preview_token=view.token, order=order, draw_pile_id=view.draw_pile_id))
        if not result.success:
            messagebox.showwarning("Cannot reorder draw cards", result.message, parent=self.gui.root)
        return result
