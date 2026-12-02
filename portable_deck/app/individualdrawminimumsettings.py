"""Per-player turn draw minimums with blank entries inheriting the common limit."""
import tkinter as tk

from ..core.turndrawminimum import normalize_individual_draw_minimums


class IndividualDrawMinimumSettings:
    def __init__(self, parent, settings, players_var, parent_enabled_var, fit_window, player_name=None):
        self.enabled = tk.BooleanVar(value=settings.get("enable_individual_draw_minimums", False))
        self.players_var = players_var
        self.parent_enabled_var = parent_enabled_var
        self.fit_window = fit_window
        self.player_name = player_name or (lambda owner: f"Player {owner + 1}")
        self.limit_vars = [tk.StringVar(value="" if value is None else str(value))
                           for value in settings.get("individual_draw_minimums", [])]
        self.labels = []
        self.check = tk.Checkbutton(parent, text="Individual draw minimums", variable=self.enabled,
                                    wraplength=280, justify="left")
        self.check.pack(anchor="w")
        self.body = tk.Frame(parent)
        tk.Label(self.body, text="Leave blank to use the common minimum. Zero removes the draw requirement.",
                 wraplength=280, justify="left").pack(anchor="w")
        self.rows = tk.Frame(self.body)
        self.rows.pack(fill="x")
        players_var.trace_add("write", self.rebuild)
        parent_enabled_var.trace_add("write", self.update)
        self.enabled.trace_add("write", self.update)
        self.rebuild()

    def update(self, *_):
        self.check.configure(state="normal" if self.parent_enabled_var.get() else "disabled")
        if self.parent_enabled_var.get() and self.enabled.get():
            self.body.pack(fill="x", padx=18, pady=4)
        else:
            self.body.pack_forget()
        self.fit_window()

    def update_names(self):
        for owner, label in enumerate(self.labels):
            label.configure(text=self.player_name(owner))

    def rebuild(self, *_):
        try:
            count = int(self.players_var.get())
        except ValueError:
            return
        if not 1 <= count <= 20:
            return
        while len(self.limit_vars) < count:
            self.limit_vars.append(tk.StringVar())
        for child in self.rows.winfo_children():
            child.destroy()
        self.labels = []
        for owner in range(count):
            label = tk.Label(self.rows, text=self.player_name(owner))
            label.grid(row=owner, column=0, sticky="w")
            self.labels.append(label)
            tk.Entry(self.rows, textvariable=self.limit_vars[owner], width=6).grid(
                row=owner, column=1, sticky="w", padx=5)
        self.update()

    def values(self):
        count = int(self.players_var.get())
        limits = [int(value.get()) if value.get().strip() else None for value in self.limit_vars[:count]]
        return {"enable_individual_draw_minimums": self.enabled.get(),
                "individual_draw_minimums": normalize_individual_draw_minimums(self.enabled.get(), limits, count)}
