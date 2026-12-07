"""Connect manual table operations to the active hotseat session."""
import shlex
import tkinter as tk
from tkinter import messagebox, simpledialog

from ..app.campaigns import COMMANDS as CAMPAIGN_COMMANDS, execute_campaign
from ..app.turnhandoff import TurnHandoffController
from ..tablecommands import COMMANDS, HANDOFF_COMMANDS, READ_ONLY, execute_table_command


def add_table_menu(gui, menu):
    submenu = tk.Menu(menu, tearoff=False)
    menu.add_cascade(label="Cards and reactions", menu=submenu)
    aids = tk.Menu(menu, tearoff=False)
    menu.add_cascade(label="Random aids", menu=aids)
    resources = tk.Menu(menu, tearoff=False)
    menu.add_cascade(label="Named resources", menu=resources)
    for command, (usage, _operation, _types) in COMMANDS.items():
        target = submenu
        if command in {"roll", "bag-fill", "bag-draw", "bags"}:
            target = aids
        elif command == "resources" or command.startswith("resource-"):
            target = resources
        target.add_command(label=command,
                            command=lambda name=command, args=usage: prompt(gui, name, args))

    campaigns = tk.Menu(menu, tearoff=False)
    menu.add_cascade(label="Campaigns", menu=campaigns)
    for command, usage in CAMPAIGN_COMMANDS.items():
        campaigns.add_command(label=command,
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
    if command in CAMPAIGN_COMMANDS:
        result = execute_campaign(game, command, args)
        show = messagebox.showinfo if result.success else messagebox.showwarning
        show(command, result.message, parent=gui.root)
        return
    result = execute_table_command(gui.session, command, args)
    if not result.success:
        messagebox.showwarning(command, result.message, parent=gui.root)
    elif command in READ_ONLY:
        messagebox.showinfo(command, result.message, parent=gui.root)
    else:
        if command in HANDOFF_COMMANDS and gui.confirm_next_turn:
            if not hasattr(gui, "turn_flow"):
                gui.turn_flow = TurnHandoffController(gui.session, enabled=True, confirm_skip=gui.confirm_skip)
            gui.turn_flow.request_reveal(game.players[game.current_player_index].name, reaction=True)
            gui.turn_handoff.show()
        gui.run_action(lambda: result)
        if command == "bag-draw" and result.value is not None:
            messagebox.showinfo("Private token", result.value, parent=gui.root)
        elif command in {"roll", "bag-draw"}:
            messagebox.showinfo(command, result.message, parent=gui.root)
