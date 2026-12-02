"""Private exchange screens for the current participant's own turn."""
import tkinter as tk
from tkinter import messagebox

from ..core.cardexchange import card_exchange_view
from ..core.selectionsnapshot import build_selection_snapshot


class CardExchangeUI:
    def __init__(self, gui):
        self.gui = gui
        self.window = None

    def close(self):
        if self.window is not None and self.window.winfo_exists():
            self.window.destroy()
        self.window = None

    def _open(self):
        self.close()
        if getattr(getattr(self.gui, "turn_flow", None), "pending", False):
            return None
        window = self.window = tk.Toplevel(self.gui.root)
        window.title("Private card exchange")
        window.transient(self.gui.root)
        window.protocol("WM_DELETE_WINDOW", self.close)
        window.bind("<Escape>", lambda _: self.close())
        window.grab_set()
        return window

    def _execute(self, action, snapshot, **parameters):
        current = build_selection_snapshot(self.gui.game)
        if (current.session, current.owner, current.hand_revision) != (
                snapshot.session, snapshot.owner, snapshot.hand_revision):
            self.close()
            messagebox.showwarning("Hand changed", "Reopen the exchange for the current hand and player.", parent=self.gui.root)
            return
        result = self.gui.run_action(lambda: self.gui.session.execute(action, **parameters))
        if not result.success:
            messagebox.showwarning("Cannot exchange cards", result.message, parent=self.gui.root)
        return result

    def _hand_choices(self, window, hand):
        tk.Label(window, text="Select your cards (one or more):").pack(anchor="w", padx=12)
        frame = tk.Frame(window)
        frame.pack(fill="both", expand=True, padx=12, pady=8)
        scroll = tk.Scrollbar(frame)
        scroll.pack(side="right", fill="y")
        choices = tk.Listbox(frame, selectmode="extended", exportselection=False,
                             width=48, height=min(12, max(3, len(hand))), yscrollcommand=scroll.set)
        choices.pack(fill="both", expand=True)
        scroll.configure(command=choices.yview)
        for card in hand:
            choices.insert("end", card)
        self.choices = choices
        return choices

    def offer(self, target):
        window = self._open()
        if window is None:
            return
        g = self.gui.game
        snapshot = build_selection_snapshot(g)
        tk.Label(window, text=f"Offer to {g.players[target].name}. No cards move until both agree.",
                 wraplength=460, justify="left").pack(padx=12, pady=10)
        choices = self._hand_choices(window, tuple(g.players[g.current_player_index].hand))
        self.submit = tk.Button(window, text="Send offer", command=lambda: self._execute(
            "request_card_exchange", snapshot, target=target, card_indices=list(choices.curselection())))
        self.submit.pack(pady=5)
        tk.Button(window, text="Close without sending", command=self.close).pack(pady=5)

    def show(self):
        view = card_exchange_view(self.gui.game)
        if not view.active:
            return
        window = self._open()
        if window is None:
            return
        snapshot = build_selection_snapshot(self.gui.game)
        tk.Label(window, text=view.message, wraplength=460, justify="left").pack(padx=12, pady=10)
        if view.offered:
            g = self.gui.game
            names = f"{g.players[view.requester].name} → {g.players[view.target].name}"
            self.offer_label = tk.Label(window, text=names + ":\n" + "\n".join(view.offered),
                                       wraplength=460, justify="left")
            self.offer_label.pack(anchor="w", padx=12, pady=5)
        if view.returned:
            tk.Label(window, text="In return:\n" + "\n".join(view.returned),
                     wraplength=460, justify="left").pack(anchor="w", padx=12, pady=5)
        if view.can_respond:
            choices = self._hand_choices(window, view.hand)
            self.submit = tk.Button(window, text="Propose selected cards in return", command=lambda: self._execute(
                "respond_card_exchange", snapshot, exchange_id=view.exchange_id, card_indices=list(choices.curselection())))
            self.submit.pack(pady=5)
        if view.can_accept:
            self.submit = tk.Button(window, text="Accept both offers — exchange cards", command=lambda: self._execute(
                "accept_card_exchange", snapshot, exchange_id=view.exchange_id))
            self.submit.pack(pady=5)
        if view.can_cancel:
            self.cancel = tk.Button(window, text="Reject / cancel exchange", command=lambda: self._execute(
                "cancel_card_exchange", snapshot, exchange_id=view.exchange_id))
            self.cancel.pack(pady=5)
        tk.Button(window, text="Close private view", command=self.close).pack(pady=8)
