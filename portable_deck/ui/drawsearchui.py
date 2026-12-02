"""Private draw-pile search and selection dialog."""
import tkinter as tk
from tkinter import messagebox


class DrawSearchUI:
    def __init__(self, gui):
        self.gui = gui
        self.window = None
        self.view = None
        self.visible = []

    def close(self):
        if self.window is not None and self.window.winfo_exists():
            self.window.destroy()
        self.window = None
        self.view = None
        self.visible = []

    def show(self):
        self.close()
        gui = self.gui
        if getattr(getattr(gui, "turn_flow", None), "pending", False):
            return
        result = gui.session.execute("search_draw_pile", draw_pile_id=gui.draw_pile_id)
        if not result.success:
            messagebox.showwarning("Cannot search", result.message, parent=gui.root)
            return result
        if hasattr(gui, "peek_ui"):
            gui.peek_ui.close()
        self.view = result.value
        window = self.window = tk.Toplevel(gui.root)
        window.title("Private draw-pile search")
        window.transient(gui.root)
        window.protocol("WM_DELETE_WINDOW", self.close)
        window.bind("<Escape>", lambda _: self.close())
        tk.Label(window, text=f"Private for {gui.game.players[self.view.viewer].name} — {self.view.pile_name}",
                 padx=12, pady=8, wraplength=460, justify="left").pack(anchor="w")
        from ..core.turndrawlimit import remaining_turn_draws
        remaining = remaining_turn_draws(gui.game)
        if remaining is not None:
            tk.Label(window, text=f"Remaining draws this turn: {remaining}").pack(anchor="w", padx=12)
        tk.Label(window, text="Choose one remaining card to take. Other cards keep their order.",
                 wraplength=460, justify="left").pack(anchor="w", padx=12)
        query = self.query = tk.StringVar()
        tk.Label(window, text="Filter by card name:").pack(anchor="w", padx=12, pady=(8, 0))
        entry = tk.Entry(window, textvariable=query)
        entry.pack(fill="x", padx=12)
        frame = tk.Frame(window)
        frame.pack(fill="both", expand=True, padx=12, pady=8)
        scroll = tk.Scrollbar(frame)
        scroll.pack(side="right", fill="y")
        self.cards_widget = tk.Listbox(frame, width=48, height=12, yscrollcommand=scroll.set,
                                      exportselection=False)
        self.cards_widget.pack(fill="both", expand=True)
        scroll.configure(command=self.cards_widget.yview)
        self.count_label = tk.Label(window)
        self.count_label.pack(anchor="w", padx=12)
        self.take_button = tk.Button(window, text="Take selected card", command=self.take, state="disabled")
        self.take_button.pack(anchor="e", padx=12, pady=4)
        tk.Button(window, text="Cancel private search", command=self.close).pack(pady=(0, 10))
        query.trace_add("write", self.filter_cards)
        self.cards_widget.bind("<<ListboxSelect>>", self.update_selection)
        self.filter_cards()
        window.grab_set()
        entry.focus_set()
        return result

    def filter_cards(self, *_):
        if self.view is None:
            return
        query = self.query.get().strip().casefold()
        self.visible = [i for i, card in enumerate(self.view.cards) if query in card.casefold()]
        self.cards_widget.delete(0, "end")
        for i in self.visible:
            self.cards_widget.insert("end", self.view.cards[i])
        self.count_label.configure(text=f"Matching cards: {len(self.visible)} / {len(self.view.cards)}")
        self.update_selection()

    def update_selection(self, *_):
        if self.view is None:
            return
        from ..core.actionavailability import ActionContext, action_availability
        available = action_availability(self.gui.game, "take_searched_card", ActionContext(draw_pile_id=self.view.draw_pile_id))
        self.take_button.configure(state="normal" if self.cards_widget.curselection() and available.allowed else "disabled")

    def take(self):
        if self.view is None or not self.cards_widget.curselection():
            return
        view = self.view
        index = self.visible[self.cards_widget.curselection()[0]]
        result = self.gui.run_action(lambda: self.gui.session.execute(
            "take_searched_card", preview_token=view.token, card_index=index, draw_pile_id=view.draw_pile_id))
        if not result.success:
            messagebox.showwarning("Cannot take card", result.message, parent=self.gui.root)
        return result
