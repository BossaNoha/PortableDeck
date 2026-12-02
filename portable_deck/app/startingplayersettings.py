"""Starting-player controls for a new game."""
import tkinter as tk
from tkinter import ttk


class StartingPlayerSettings:
    MODES = {"first": "First player (default)", "chosen": "Choose player", "random": "Random player"}

    def __init__(self, parent, settings, players_var, fit_window, player_name=None):
        self.players_var = players_var
        self.fit_window = fit_window
        self.player_name = player_name or (lambda owner: f"Player {owner + 1}")
        mode = settings.get("starting_player_mode", "first")
        self.mode = tk.StringVar(value=self.MODES[mode])
        self.player_index = tk.IntVar(value=settings.get("starting_player_index", 0))
        self.rotate = tk.BooleanVar(value=settings.get("rotate_starting_player_on_restart", False))
        self.extra_cards = tk.StringVar(value=str(settings.get("starting_player_extra_cards", 0)))
        self.active = tk.BooleanVar(value=mode != "first" or self.rotate.get() or settings.get("starting_player_extra_cards", 0) > 0)
        frame = tk.LabelFrame(parent, text="Starting player", padx=5, pady=4)
        frame.pack(fill="x", pady=4)
        ttk.Combobox(frame, state="readonly", textvariable=self.mode, values=list(self.MODES.values()),
                     width=24).pack(anchor="w")
        self.choice = ttk.Combobox(frame, state="readonly", width=24)
        self.choice.bind("<<ComboboxSelected>>", lambda _: self.player_index.set(self.choice.current()))
        tk.Checkbutton(frame, text="Rotate starter on restart / new deal", variable=self.rotate,
                       command=self.update, wraplength=280, justify="left").pack(anchor="w")
        tk.Label(frame, text="Rotation takes priority over a new random choice on restart or new deal. Dealing and seats stay in the same order.",
                 wraplength=280, justify="left").pack(anchor="w", pady=3)
        bonus = tk.Frame(frame)
        bonus.pack(anchor="w", pady=3)
        tk.Label(bonus, text="Extra starting cards:").pack(side="left")
        tk.Spinbox(bonus, from_=0, to=100000, width=6, textvariable=self.extra_cards).pack(side="left", padx=4)
        tk.Label(frame, text="Added to the starter's hand from that player's source. Zero disables the bonus.",
                 wraplength=280, justify="left").pack(anchor="w")
        self.extra_cards.trace_add("write", self.update)
        self.mode.trace_add("write", self.update)
        players_var.trace_add("write", self.refresh_players)
        self.refresh_players()
        self.update()

    def refresh_players(self, *_):
        try:
            count = int(self.players_var.get())
        except ValueError:
            return
        if not 1 <= count <= 20:
            return
        index = self.player_index.get()
        if not 0 <= index < count:
            index = 0
            self.player_index.set(index)
        self.choice.configure(values=[f"{i + 1}: {self.player_name(i)}" for i in range(count)])
        self.choice.current(index)

    def update(self, *_):
        mode = next(key for key, label in self.MODES.items() if label == self.mode.get())
        try: bonus = int(self.extra_cards.get())
        except ValueError: bonus = 0
        self.active.set(mode != "first" or self.rotate.get() or bonus > 0)
        if mode == "chosen": self.choice.pack(anchor="w", pady=3)
        else: self.choice.pack_forget()
        self.fit_window()

    def values(self):
        mode = next(key for key, label in self.MODES.items() if label == self.mode.get())
        return {"starting_player_mode": mode, "starting_player_index": self.player_index.get(),
                "rotate_starting_player_on_restart": self.rotate.get(),
                "starting_player_extra_cards": int(self.extra_cards.get())}
