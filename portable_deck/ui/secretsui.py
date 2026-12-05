"""Private hotseat controls for hidden cards."""
import shlex
import tkinter as tk
from tkinter import messagebox, simpledialog
from ..secretcommands import (
    COMMANDS, GROUP_COMMANDS, PRIVATE_GROUP_COMMANDS, SLOT_HELP, execute_secret_command, secret_command_enabled,
)


def add_secret_menu(gui, menu):
    for title, commands in (
        ("Secret actions", {name: entry for name, entry in COMMANDS.items() if name not in GROUP_COMMANDS}),
        ("Group choices", GROUP_COMMANDS),
    ):
        options = [(name, label, usage) for name, (action, label, usage) in commands.items()
                   if secret_command_enabled(gui.game, action)]
        if not options:
            continue
        submenu = tk.Menu(menu, tearoff=False)
        menu.add_cascade(label=title, menu=submenu)
        for command, label, usage in options:
            submenu.add_command(label=label + "...", command=lambda c=command, l=label, u=usage: prompt(gui, c, l, u))


def prompt(gui, command, label, usage):
    game = gui.game
    viewer = game.current_player_index
    if getattr(getattr(gui, "turn_flow", None), "pending", False):
        return
    if usage:
        instruction = f"{usage}\n{SLOT_HELP}" if "SLOT" in usage else usage
        options = {"show": "*"} if command in PRIVATE_GROUP_COMMANDS else {}
        answer = simpledialog.askstring(label, instruction, parent=gui.root, **options)
    elif command in GROUP_COMMANDS:
        answer = "" if messagebox.askokcancel(label, f"{label}?", parent=gui.root) else None
    elif command == "secret-role":
        answer = "" if messagebox.askokcancel(label, "Open your private role view?", parent=gui.root) else None
    else:
        answer = "" if messagebox.askokcancel(label, "Shuffle into the current draw source?", parent=gui.root) else None
    if (answer is None or gui.game is not game or viewer != game.current_player_index
            or getattr(getattr(gui, "turn_flow", None), "pending", False)):
        return
    try:
        args = shlex.split(answer)
        choice = None
        if command == "disguise-swap":
            decision = messagebox.askyesnocancel(label, "Privately swap the selected slots?", parent=gui.root)
            if decision is None or gui.game is not game or viewer != game.current_player_index:
                return
            choice = "swap" if decision else "keep"
        result = execute_secret_command(gui.session, command, args, getattr(gui, "draw_pile_id", "main"), choice=choice)
    except ValueError as error:
        messagebox.showwarning(label, str(error), parent=gui.root)
        return
    if not result.success:
        messagebox.showwarning(label, result.message, parent=gui.root)
    elif command == "secret-role":
        view = result.value
        notes = [f"{note['player']} — {note['indicator']}" for note in view["knowledge"]]
        messagebox.showinfo(label, "\n".join([view["role"], *notes]), parent=gui.root)
    elif command == "phase-cards":
        cards = "\n".join(f"{index}. {card}" for index, card in enumerate(result.value, 1))
        messagebox.showinfo(label, cards or "This phase set is empty.", parent=gui.root)
    elif command == "peek-slot":
        messagebox.showinfo(label, result.value, parent=gui.root)
    else:
        gui.run_action(lambda: result)
