"""Dialogs for choosing sessions and editing their roster."""
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

from .seating import Seating, validate_game_names
from ..ui.contentscrollarea import ContentScrollArea


class RosterDialog(simpledialog.Dialog):
    def __init__(self, parent, settings, seating=None, count=0, minimum_players=1):
        self.settings = settings
        self.seating = seating
        self.minimum_players = minimum_players
        self.names = list(seating.players) if seating else [""] * count
        self.names.extend([""] * (minimum_players - len(self.names)))
        super().__init__(parent, "Manage session" if seating else "New session")

    def body(self, master):
        tk.Label(master, text="Session name").pack(anchor="w")
        self.name = tk.Entry(master, width=36)
        self.name.insert(0, self.seating.name if self.seating else "")
        self.name.pack(fill="x", pady=(0, 8))
        self.viewport = ContentScrollArea(master, width=360, fit_window=lambda: None)
        self.viewport.pack(fill="both", expand=True)
        self.rows = self.viewport.contents
        if self.seating:
            tk.Button(master, text="Add player", command=self.add_player).pack(anchor="w")
        self.render()
        return self.name

    def render(self):
        for widget in self.rows.winfo_children():
            widget.destroy()
        self.inputs = []
        for index, name in enumerate(self.names):
            tk.Label(self.rows, text=f"Player {index + 1}").grid(row=index, column=0, sticky="w")
            entry = tk.Entry(self.rows, width=22)
            entry.insert(0, name)
            entry.grid(row=index, column=1, padx=5, pady=2)
            self.inputs.append(entry)
            if self.seating:
                tk.Button(self.rows, text="Remove", command=lambda i=index: self.remove_player(i),
                          state="normal" if len(self.names) > self.minimum_players else "disabled").grid(row=index, column=2)
        self.viewport.schedule_resize()

    def add_player(self):
        if len(self.inputs) == 20:
            messagebox.showerror("Could not add player", "A session can have up to 20 players.", parent=self)
            return
        self.names = [entry.get() for entry in self.inputs] + [""]
        self.render()
        self.inputs[-1].focus_set()

    def remove_player(self, index):
        self.names = [entry.get() for entry in self.inputs]
        del self.names[index]
        self.render()

    def validate(self):
        names = [entry.get().strip() for entry in self.inputs]
        used = {name.casefold() for name in names if name}
        for index, name in enumerate(names):
            if name:
                continue
            number = index + 1
            while f"player{number}" in used:
                number += 1
            names[index] = f"Player{number}"
            used.add(names[index].casefold())
        try:
            self.result = (self.seating.with_roster(self.name.get(), names) if self.seating
                           else Seating.create(self.name.get(), names, self.settings))
        except ValueError as error:
            messagebox.showerror("Invalid session", str(error), parent=self)
            return False
        return True


class SessionPicker(simpledialog.Dialog):
    def __init__(self, parent, entries, *, browse_dir=None, title="Load session"):
        self.entries = entries
        self.browse_dir = browse_dir
        super().__init__(parent, title)

    def body(self, master):
        self.options = tk.Listbox(master, width=58, height=10, exportselection=False)
        bar = tk.Scrollbar(master, command=self.options.yview)
        bar.pack(side="right", fill="y")
        self.options.configure(yscrollcommand=bar.set)
        self.options.pack(side="left", fill="both", expand=True)
        for label, _ in self.entries:
            self.options.insert("end", label)
        if self.entries:
            self.options.selection_set(0)
        self.options.bind("<Double-1>", self.ok)
        return self.options

    def buttonbox(self):
        super().buttonbox()
        if self.browse_dir is not None:
            tk.Button(self, text="Browse…", command=self.browse).pack(pady=(0, 8))

    def browse(self):
        path = filedialog.askopenfilename(parent=self, initialdir=self.browse_dir,
                                         filetypes=(("Session files", "*.json"),))
        if path:
            self.result = path
            self.cancel()

    def validate(self):
        chosen = self.options.curselection()
        if not chosen:
            return False
        self.result = self.entries[chosen[0]][1]
        return True


class PlayerMappingDialog(simpledialog.Dialog):
    def __init__(self, parent, game, seating):
        self.old_names = [player.name for player in game.players]
        self.seating = seating
        super().__init__(parent, "Assign players")

    def body(self, master):
        self.summary = tk.Label(master, wraplength=410, justify="left")
        self.summary.pack(anchor="w", pady=(0, 8))
        tk.Button(master, text="Edit session players…", command=self.edit_roster).pack(anchor="w")
        viewport = ContentScrollArea(master, width=410, fit_window=lambda: None)
        viewport.pack(fill="both", expand=True)
        rows = viewport.contents
        tk.Label(rows, text="Saved player").grid(row=0, column=0, sticky="w")
        tk.Label(rows, text="Session player").grid(row=0, column=1, sticky="w")
        self.choices = []
        for row, name in enumerate(self.old_names, 1):
            tk.Label(rows, text=f"{row}. {name}", wraplength=200, justify="left").grid(
                row=row, column=0, sticky="w", padx=(0, 12))
            choice = ttk.Combobox(rows, state="readonly")
            choice.grid(row=row, column=1, pady=2)
            self.choices.append(choice)
        self.refresh_choices()
        return self.choices[0]

    def refresh_choices(self):
        names = {name.casefold(): name for name in self.seating.players}
        selected = [names.get(choice.get().casefold(), "") for choice in self.choices]
        used = set(selected)
        for choice, saved_name, current in zip(self.choices, self.old_names, selected):
            match = names.get(saved_name.casefold(), "")
            choice.configure(values=self.seating.players)
            if not current and match not in used:
                current = match
                used.add(match)
            choice.set(current)
        seats, players = len(self.old_names), len(names)
        summary = f"Saved game: {seats} seats. Session: {players} players."
        if players < seats:
            summary += f" Add {seats - players} players to fill the saved seats."
        elif players > seats:
            summary += " Players without a seat can join the next game."
        self.summary.configure(text=summary)

    def edit_roster(self):
        roster = RosterDialog(self, self.seating.settings, seating=self.seating,
                              minimum_players=len(self.old_names)).result
        self.grab_set()
        if roster is not None:
            self.seating = roster
            self.refresh_choices()

    def validate(self):
        names = [choice.get() for choice in self.choices]
        try:
            validate_game_names(len(self.old_names), self.seating, names)
        except ValueError as error:
            messagebox.showerror("Invalid assignment", str(error), parent=self)
            return False
        self.result = self.seating, names
        return True
