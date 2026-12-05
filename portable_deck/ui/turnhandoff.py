"""Client-only privacy curtain while a hotseat device changes hands."""
import tkinter as tk


class TurnHandoff:
    def __init__(self, gui):
        self.gui = gui
        self.visible = False

    def show(self):
        if hasattr(self.gui, "pile_discard_ui"):
            self.gui.pile_discard_ui.close()
        if hasattr(self.gui, "pile_take_ui"):
            self.gui.pile_take_ui.close()
        if hasattr(self.gui, "pile_cards_ui"):
            self.gui.pile_cards_ui.close()
        if hasattr(self.gui, "exchange_ui"):
            self.gui.exchange_ui.close()
        if hasattr(self.gui, "search_ui"):
            self.gui.search_ui.close()
        if hasattr(self.gui, "peek_ui"):
            self.gui.peek_ui.close()
        if self.visible:
            return
        self.visible = True
        self.widgets = [(widget, widget.pack_info())
                        for widget in (self.gui.options_bar, self.gui.layout_frame)]
        for widget, _ in self.widgets:
            widget.pack_forget()
        self.frame = tk.Frame(self.gui.root, padx=24, pady=24)
        self.frame.pack(fill="both", expand=True)
        panel = tk.Frame(self.frame)
        panel.place(relx=.5, rely=.5, anchor="center")
        reveal_only = getattr(self.gui.turn_flow, "reveal_only", False)
        reaction = getattr(self.gui.turn_flow, "reaction", False)
        title = (f"New deal — pass the device to {self.gui.game.players[self.gui.game.current_player_index].name}"
                 if reveal_only else "Pass the device to the next player")
        if reaction:
            title = f"Pass the device to {self.gui.game.players[self.gui.game.current_player_index].name}"
        tk.Label(panel, text=title, font=("TkDefaultFont", 18, "bold"),
                 wraplength=500, justify="center").pack(pady=(0, 12))
        tk.Label(panel, text="Cards stay hidden until the next player is ready.",
                 wraplength=500, justify="center").pack(pady=(0, 20))
        ready_label = "Ready — show cards" if reaction else "Start next turn — show cards"
        self.ready = tk.Button(panel, text=ready_label, command=self.confirm)
        self.ready.pack(pady=5)
        self.back = tk.Button(panel, text="Cancel handoff", command=self.cancel)
        if not reveal_only:
            self.back.pack(pady=5)
        self.ready.focus_set()
        self.gui.root.update_idletasks()

    def confirm(self):
        if not self.visible or self.gui.turn_flow.completing:
            return None
        self.ready.configure(state="disabled")
        self.back.configure(state="disabled")
        try:
            result = self.gui.turn_flow.confirm()
            if result.success:
                self._reveal()
            return result
        finally:
            if self.visible:
                self.ready.configure(state="normal")
                self.back.configure(state="normal")

    def cancel(self):
        if self.visible and not self.gui.turn_flow.completing:
            result = self.gui.turn_flow.cancel()
            if result.success:
                self._reveal()
            return result

    def _reveal(self):
        self.frame.destroy()
        for widget, packing in self.widgets:
            widget.pack(**packing)
        self.visible = False
        self.gui.next_button.focus_set()
