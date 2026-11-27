"""Optional starting hand size for each player."""
import tkinter as tk


class InitialHandSettings:
    def __init__(self, parent, settings, players_var, default_count_var, fit_window, player_name):
        self.enabled = tk.BooleanVar(value=settings.get("enable_individual_initial_hands", False))
        self.players_var = players_var
        self.default_count_var = default_count_var
        self.fit_window = fit_window
        self.player_name = player_name or (lambda owner: f"Player {owner + 1}")
        self.count_vars = [tk.StringVar(value=str(count)) for count in settings.get("initial_hand_counts", [])]
        self.labels = []
        tk.Checkbutton(parent, text="Individual starting hand sizes", variable=self.enabled,
                       command=self.update).pack(anchor="w")
        tk.Label(parent, text="When disabled, the common Starting hand count applies to everyone.",
                 wraplength=280, justify="left").pack(anchor="w")
        self.body = tk.Frame(parent)
        players_var.trace_add("write", self.rebuild)
        self.rebuild()

    def update(self):
        if self.enabled.get(): self.body.pack(fill="x", pady=4)
        else: self.body.pack_forget()
        self.fit_window()

    def update_names(self):
        for owner, label in enumerate(self.labels):
            label.configure(text=self.player_name(owner))

    def rebuild(self, *_):
        try:
            players = int(self.players_var.get())
            default = int(self.default_count_var.get())
        except ValueError:
            return
        if not 1 <= players <= 20:
            return
        while len(self.count_vars) < players:
            self.count_vars.append(tk.StringVar(value=str(default)))
        for widget in self.body.winfo_children():
            widget.destroy()
        self.labels = []
        for owner in range(players):
            label = tk.Label(self.body, text=self.player_name(owner))
            label.grid(row=owner, column=0, sticky="w")
            self.labels.append(label)
            tk.Spinbox(self.body, from_=0, to=100000, width=6, textvariable=self.count_vars[owner]).grid(
                row=owner, column=1, sticky="w", padx=5)
        self.update()

    def values(self):
        counts = [int(value.get()) for value in self.count_vars[:int(self.players_var.get())]]
        if any(count < 0 for count in counts):
            raise ValueError("Initial hand counts must be nonnegative.")
        return {"enable_individual_initial_hands": self.enabled.get(), "initial_hand_counts": counts}
