"""Initial cards for each shared discard pile."""
import tkinter as tk
from tkinter import ttk


class InitialDiscardSettings:
    def __init__(self, parent, settings, pile_count_var, fit_window):
        self.enabled = tk.BooleanVar(value=settings.get("enable_initial_discard_piles", False))
        self.pile_count_var = pile_count_var
        self.fit_window = fit_window
        self.source_options = lambda: ["main"]
        self.rows = {}
        self.cache = {entry["pile"]: (str(entry["count"]), entry["source"])
                      for entry in settings.get("initial_discard_piles", [])}
        frame = tk.LabelFrame(parent, text="Initial discard cards", padx=5, pady=4)
        frame.pack(fill="x", pady=4)
        tk.Checkbutton(frame, text="Fill shared discard piles at game start", variable=self.enabled,
                       command=self.update, wraplength=280, justify="left").pack(anchor="w")
        self.body = tk.Frame(frame)
        self.contents = tk.Frame(self.body)
        self.contents.pack(fill="x")
        tk.Label(self.body, text="After hands, personal piles and table cards. Last dealt card is on top.",
                 wraplength=280, justify="left").pack(anchor="w")
        pile_count_var.trace_add("write", self.rebuild)
        self.rebuild()

    def update(self):
        if self.enabled.get(): self.body.pack(fill="x")
        else: self.body.pack_forget()
        self.fit_window()

    def rebuild(self, *_):
        try:
            count = int(self.pile_count_var.get())
        except ValueError:
            return
        if not 1 <= count <= 20:
            return
        self.cache.update({pile: (row["count"].get(), row["source"].get()) for pile, row in self.rows.items()})
        for widget in self.contents.winfo_children():
            widget.destroy()
        self.rows = {}
        for pile in range(count):
            amount, source = self.cache.get(pile, ("0", "main"))
            row = {"count": tk.StringVar(value=amount), "source": tk.StringVar(value=source)}
            self.rows[pile] = row
            frame = tk.LabelFrame(self.contents, text=f"Shared discard {pile + 1}", padx=4, pady=3)
            frame.pack(fill="x", pady=3)
            tk.Label(frame, text="Starting cards:").grid(row=0, column=0, sticky="w")
            tk.Spinbox(frame, from_=0, to=100000, width=6, textvariable=row["count"]).grid(row=0, column=1, sticky="w")
            tk.Label(frame, text="From shared pile:").grid(row=1, column=0, sticky="w")
            choice = ttk.Combobox(frame, textvariable=row["source"], values=self.source_options(), width=17)
            choice.configure(postcommand=lambda w=choice: w.configure(values=self.source_options()))
            choice.grid(row=1, column=1, sticky="w")
        self.update()

    def values(self):
        setup = []
        for pile, row in self.rows.items():
            count = int(row["count"].get())
            if count < 0:
                raise ValueError("Initial discard counts must be nonnegative.")
            if count:
                setup.append(dict(pile=pile, count=count, source=row["source"].get()))
        return {"enable_initial_discard_piles": self.enabled.get(), "initial_discard_piles": setup}
