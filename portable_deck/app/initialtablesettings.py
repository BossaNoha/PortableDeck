"""Controls for optional initial face-up cards on the shared table."""
import tkinter as tk
from tkinter import ttk


class InitialTableSettings:
    def __init__(self, parent, settings, fit_window):
        self.enabled = tk.BooleanVar(value=settings.get("enable_initial_table_cards", False))
        self.count = tk.StringVar(value=str(settings.get("initial_table_card_count", 0)))
        self.source = tk.StringVar(value=settings.get("initial_table_source", "main"))
        self.source_options = lambda: ["main"]
        frame = tk.LabelFrame(parent, text="Initial table cards", padx=5, pady=4)
        frame.pack(fill="x", pady=4)
        self.body = tk.Frame(frame)
        def update():
            if self.enabled.get(): self.body.pack(fill="x")
            else: self.body.pack_forget()
            fit_window()
        tk.Checkbutton(frame, text="Place face-up cards at game start", variable=self.enabled,
                       command=update, wraplength=280, justify="left").pack(anchor="w")
        tk.Label(self.body, text="Count:").grid(row=0, column=0, sticky="w")
        tk.Spinbox(self.body, from_=0, to=100000, width=6, textvariable=self.count).grid(row=0, column=1, sticky="w")
        tk.Label(self.body, text="From shared pile:").grid(row=1, column=0, sticky="w")
        self.choice = ttk.Combobox(self.body, textvariable=self.source, values=["main"], width=17,
                                   postcommand=lambda: self.choice.configure(values=self.source_options()))
        self.choice.grid(row=1, column=1, sticky="w")
        tk.Label(self.body, text="After hands and personal piles, at automatic table positions.",
                 wraplength=280, justify="left").grid(row=2, column=0, columnspan=2, sticky="w")
        update()

    def values(self):
        return {"enable_initial_table_cards": self.enabled.get(),
                "initial_table_card_count": int(self.count.get()), "initial_table_source": self.source.get()}
