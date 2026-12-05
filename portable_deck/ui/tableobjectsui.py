"""Connect manual table operations to the active hotseat session."""
import shlex
import tkinter as tk
from tkinter import messagebox, simpledialog

from ..tablecommands import COMMANDS, READ_ONLY, execute_table_command


def add_table_menu(gui, menu):
    submenu = tk.Menu(menu, tearoff=False)
    menu.add_cascade(label="Cards and reactions", menu=submenu)
    for command, (usage, _operation, _types) in COMMANDS.items():
        submenu.add_command(label=command,
                            command=lambda name=command, args=usage: prompt(gui, name, args))


def prompt(gui, command, usage):
    game = gui.game
    if getattr(getattr(gui, "turn_flow", None), "pending", False):
        return
    viewer = game.current_player_index
    if usage:
        answer = simpledialog.askstring(command, f"{usage}\nNumbers start at 1. Quote names containing spaces.",
                                       parent=gui.root)
        if answer is None:
            return
    else:
        answer = ""
    if gui.game is not game or viewer != game.current_player_index or getattr(getattr(gui, "turn_flow", None), "pending", False):
        return
    try:
        args = shlex.split(answer)
    except ValueError as error:
        messagebox.showwarning(command, str(error), parent=gui.root)
        return
    result = execute_table_command(gui.session, command, args)
    if not result.success:
        messagebox.showwarning(command, result.message, parent=gui.root)
    elif command in READ_ONLY:
        messagebox.showinfo(command, result.message, parent=gui.root)
    else:
        gui.run_action(lambda: result)
