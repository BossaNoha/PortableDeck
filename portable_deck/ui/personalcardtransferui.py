"""Select public personal-pile cards and transfer them in one core action."""
import tkinter as tk
from tkinter import ttk, messagebox

from ..core.actionavailability import action_availability
from ..core.actionerrors import ActionValidationError
from ..core.piletransfer import transfer_pile_options, transfer_source_view
from ..core.selectionsnapshot import build_selection_snapshot


class PersonalCardTransferUI:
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
        if getattr(getattr(self.gui, "turn_flow", None), "pending", False):
            return
        available = action_availability(self.gui.game, "transfer_personal_cards")
        if not available.allowed:
            messagebox.showwarning("Cannot transfer cards", available.reason, parent=self.gui.root)
            return
        self.snapshot = build_selection_snapshot(self.gui.game)
        self.sources, self.targets = transfer_pile_options(self.gui.game)
        dialog = self.window = tk.Toplevel(self.gui.root)
        dialog.title("Transfer selected pile cards")
        dialog.transient(self.gui.root)
        dialog.protocol("WM_DELETE_WINDOW", self.close)
        dialog.bind("<Escape>", lambda _: self.close())
        tk.Label(dialog, text="Source:").pack(anchor="w", padx=12, pady=(8, 0))
        self.source_choice = ttk.Combobox(dialog, state="readonly", width=48,
                                        values=[f"{p.name} ({p.card_count} cards)" for p in self.sources])
        self.source_choice.pack(fill="x", padx=12)
        self.source_choice.current(0)
        self.source_choice.bind("<<ComboboxSelected>>", self.refresh_source)
        tk.Label(dialog, text="Destination:").pack(anchor="w", padx=12, pady=(8, 0))
        self.target_choice = ttk.Combobox(dialog, state="readonly", width=48,
                                        values=[p.name for p in self.targets])
        self.target_choice.pack(fill="x", padx=12)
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
        self.submit = tk.Button(dialog, text="Transfer selected cards", command=self.transfer, state="disabled")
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
            self.view = transfer_source_view(self.gui.game, source.owner, source.pile_index)
        except ActionValidationError as error:
            messagebox.showwarning("Cannot select pile", str(error), parent=self.window)
            return
        for index, card in enumerate(reversed(self.view.cards)):
            self.cards.insert("end", card + (" (top)" if index == 0 else ""))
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
        source_index, target_index = self.source_choice.current(), self.target_choice.current()
        if not (0 <= source_index < len(self.sources) and 0 <= target_index < len(self.targets)):
            return
        source, target, view = self.sources[source_index], self.targets[target_index], self.view
        if (source.owner, source.pile_index) != (view.owner, view.pile_index):
            return
        selected = self.cards.curselection()
        if not selected:
            return
        indices = [len(view.cards) - index - 1 for index in selected]
        result = self.gui.run_action(lambda: self.gui.session.execute("transfer_personal_cards",
            source_owner=view.owner, source_pile=view.pile_index, target_owner=target.owner,
            target_pile=target.pile_index, card_indices=indices, expected_source=view.cards))
        if not result.success:
            messagebox.showwarning("Cannot transfer cards", result.message, parent=self.gui.root)
        return result
