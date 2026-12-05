"""Argument notation shared by the hotseat interfaces."""
from .core.actionavailability import action_availability

COMMANDS = {
    "blind-swap": ("blind_swap", "Swap hidden slots", "SLOT SLOT"),
    "peek-slot": ("peek_hidden_slot", "Peek at a hidden slot", "SLOT"),
}
SLOT_HELP = "Slot notation: t:CARD for table, p:PLAYER:PILE:CARD for personal piles (bottom first). Numbers start at 1."


def parse_slot(value):
    kind, *numbers = value.split(":")
    if (kind, len(numbers)) not in {("t", 1), ("p", 3)}:
        raise ValueError(SLOT_HELP)
    indices = tuple(int(number) - 1 for number in numbers)
    if any(index < 0 for index in indices):
        raise ValueError(SLOT_HELP)
    return ("table" if kind == "t" else "pile", *indices)


def execute_secret_command(session, command, args, draw_pile_id="main"):
    action, _, usage = COMMANDS[command]
    if len(args) != len(usage.split()):
        raise ValueError(f"Use {command} {usage}.")
    if command == "blind-swap":
        return session.execute(action, first=parse_slot(args[0]), second=parse_slot(args[1]))
    viewer = session.game.current_player_index
    return session.execute(action, slot=parse_slot(args[0]), viewer=viewer)


def secret_command_enabled(game, action):
    return action_availability(game, action).code != "action_disabled"
