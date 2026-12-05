"""Select public personal-pile cards and transfer them in one core action."""
import tkinter as tk
from tkinter import ttk, messagebox

from ..core.actionavailability import action_availability
from ..core.actionerrors import ActionValidationError
from ..core.piletransfer import transfer_pile_options, transfer_source_view, accessible_pile_options
from ..core.pileoptions import discard_destinations
from ..core.drawpiles import draw_pile_options
from ..core.selectionsnapshot import build_selection_snapshot


class PersonalCardTransferUI:
    def __init__(self, gui, action="transfer_personal_cards"):
        labels = {
            "return_personal_cards": ("Return selected pile cards to draw pile", "Return selected cards", "Cannot return cards"),
            "transfer_personal_cards": ("Transfer selected pile cards", "Transfer selected cards", "Cannot transfer cards"),
            "take_personal_cards": ("Take selected pile cards into hand", "Take selected cards", "Cannot take cards"),
            "discard_personal_cards": ("Discard selected pile cards", "Discard selected cards", "Cannot discard cards"),
        }
        if action not in labels:
            raise ValueError("Unsupported personal-card action.")
        self.gui = gui
        self.action = action
        self.to_draw = action == "return_personal_cards"
        self.to_hand = action == "take_personal_cards"
        self.to_discard = action == "discard_personal_cards"
        self.title, self.submit_text, self.error_title = labels[action]
        self.window = None
        self.view = None

    def close(self):
        if self.window is not None and self.window.winfo_exists():
            self.window.destroy()
        self.window = None
        self.view = None

    def show(self):
        self.close()
        if getattr(getattr(self.gui, "turn_flow", None), "pending", False):
            return
        available = action_availability(self.gui.game, self.action)
        if not available.allowed:
            messagebox.showwarning(self.error_title, available.reason, parent=self.gui.root)
            return
        self.snapshot = build_selection_snapshot(self.gui.game)
        if self.to_hand or self.to_discard or self.to_draw:
            self.sources = tuple(pile for pile in accessible_pile_options(self.gui.game) if pile.card_count)
            self.targets = (draw_pile_options(self.gui.game) if self.to_draw else
                            discard_destinations(self.gui.game, self.snapshot.owner) if self.to_discard else ())
        else:
            self.sources, self.targets = transfer_pile_options(self.gui.game)
        dialog = self.window = tk.Toplevel(self.gui.root)
        dialog.title(self.title)
        dialog.transient(self.gui.root)
        dialog.protocol("WM_DELETE_WINDOW", self.close)
        dialog.bind("<Escape>", lambda _: self.close())
        tk.Label(dialog, text="Source:").pack(anchor="w", padx=12, pady=(8, 0))
        self.source_choice = ttk.Combobox(dialog, state="readonly", width=48,
                                        values=[f"{p.name} ({p.card_count} cards)" for p in self.sources])
        self.source_choice.pack(fill="x", padx=12)
        self.source_choice.current(0)
        self.source_choice.bind("<<ComboboxSelected>>", self.refresh_source)
        if not self.to_hand:
            tk.Label(dialog, text="Destination:").pack(anchor="w", padx=12, pady=(8, 0))
            self.target_choice = ttk.Combobox(dialog, state="readonly", width=48,
                                            values=[p.name for p in self.targets])
            self.target_choice.pack(fill="x", padx=12)
            if self.to_discard or self.to_draw:
                self.target_choice.current(0)
            if self.to_draw:
                selected_source = getattr(self.gui, "draw_pile_id", "main")
                self.target_choice.current(next((i for i, p in enumerate(self.targets) if p.id == selected_source), 0))
                self.destination_end = tk.StringVar(value="top")
                tk.Radiobutton(dialog, text="Place on top", variable=self.destination_end, value="top").pack(anchor="w", padx=12)
                tk.Radiobutton(dialog, text="Place at bottom", variable=self.destination_end, value="bottom").pack(anchor="w", padx=12)
        tk.Label(dialog, text="Select one or more cards (top first). Their relative order is preserved.",
                 wraplength=460, justify="left").pack(anchor="w", padx=12, pady=(8, 0))
        frame = tk.Frame(dialog)
        frame.pack(fill="both", expand=True, padx=12, pady=5)
        scroll = tk.Scrollbar(frame)
        scroll.pack(side="right", fill="y")
        self.cards = tk.Listbox(frame, selectmode="extended", exportselection=False,
                               width=48, height=10, yscrollcommand=scroll.set)
        self.cards.pack(fill="both", expand=True)
        scroll.configure(command=self.cards.yview)
        self.submit = tk.Button(dialog, text=self.submit_text,
                                command=self.transfer, state="disabled")
        self.submit.pack(pady=5)
        tk.Button(dialog, text="Cancel", command=self.close).pack(pady=(0, 8))
        self.cards.bind("<<ListboxSelect>>", self.update_selection)
        self.refresh_source()
        dialog.grab_set()

    def update_selection(self, *_):
        self.submit.configure(state="normal" if self.cards.curselection() else "disabled")

    def refresh_source(self, *_):
        self.view = None
        self.cards.delete(0, "end")
        self.submit.configure(state="disabled")
        index = self.source_choice.current()
        if not 0 <= index < len(self.sources):
            return
        source = self.sources[index]
        try:
            self.view = transfer_source_view(self.gui.game, source.owner, source.pile_index, action=self.action)
        except ActionValidationError as error:
            messagebox.showwarning("Cannot select pile", str(error), parent=self.window)
            return
        for index, card in enumerate(reversed(self.view.cards)):
            self.cards.insert("end", (card or "Face down") + (" (top)" if index == 0 else ""))
        if self.to_hand or self.to_discard or self.to_draw:
            return
        target_index = self.target_choice.current()
        if (target_index < 0 or (self.targets[target_index].owner, self.targets[target_index].pile_index)
                == (source.owner, source.pile_index)):
            self.target_choice.current(next(i for i, p in enumerate(self.targets)
                                            if (p.owner, p.pile_index) != (source.owner, source.pile_index)))

    def transfer(self):
        if self.view is None:
            return
        current = build_selection_snapshot(self.gui.game)
        if (current.session, current.owner) != (self.snapshot.session, self.snapshot.owner):
            self.close()
            messagebox.showwarning("Turn changed", "Reopen the pile selector for the current player.", parent=self.gui.root)
            return
        source_index = self.source_choice.current()
        if not 0 <= source_index < len(self.sources):
            return
        source, view = self.sources[source_index], self.view
        if (source.owner, source.pile_index) != (view.owner, view.pile_index):
            return
        selected = self.cards.curselection()
        if not selected:
            return
        indices = [len(view.cards) - index - 1 for index in selected]
        parameters = dict(card_indices=indices, expected_source=view.cards)
        if self.to_hand:
            parameters.update(owner=view.owner, pile_index=view.pile_index)
        else:
            target_index = self.target_choice.current()
            if not 0 <= target_index < len(self.targets):
                return
            target = self.targets[target_index]
            if self.to_draw:
                parameters.update(owner=view.owner, pile_index=view.pile_index,
                                  draw_pile_id=target.id, destination_end=self.destination_end.get())
            elif self.to_discard:
                parameters.update(owner=view.owner, pile_index=view.pile_index,
                                  discard_pile_index=target.pile_index, personal=target.personal)
            else:
                parameters.update(source_owner=view.owner, source_pile=view.pile_index,
                                  target_owner=target.owner, target_pile=target.pile_index)
        result = self.gui.run_action(lambda: self.gui.session.execute(self.action, **parameters))
        if not result.success:
            messagebox.showwarning(self.error_title, result.message, parent=self.gui.root)
        elif self.to_draw:
            self.close()
        return result
