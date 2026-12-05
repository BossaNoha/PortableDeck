"""Argument notation shared by the hotseat interfaces."""
PRIVATE_GROUP_COMMANDS = {"submit-card", "submit-response", "select-cards", "select-phases", "vote"}
VARIABLE_CARD_COMMANDS = {"submit-response": 2, "select-cards": 1, "select-phases": 2}
GROUP_COMMANDS = {
    "open-phases": ("group_open", "Open joint phase selection", "SIZE"),
    "phase-cards": ("group_phase_cards", "View your private phase set", "PILE"),
    "select-phases": ("group_select_phases", "Lock phases from your private set", "PILE CARD [CARD ...]"),
    "pass-hands": ("group_pass_hands", "Pass all remaining hands", "left|right"),
    "open-selection": ("group_open", "Open a joint table selection", "SIZE"),
    "select-cards": ("group_submit", "Lock cards for the joint table reveal", "CARD [CARD ...]"),
    "open-ballot": ("group_open", "Open a secret ballot", "number|player|yes-no summary|named"),
    "vote": ("group_vote", "Cast a sealed vote", "CHOICE"),
    "open-anonymous": ("group_open", "Open anonymous submissions", ""),
    "open-responses": ("group_open", "Open anonymous multi-card responses", "SIZE"),
    "submit-response": ("group_submit", "Submit an ordered anonymous response", "CARD CARD [...]"),
    "choose-response": ("group_winner", "Name a winning response", "RESPONSE"),
    "submit-card": ("group_submit", "Submit one anonymous card", "CARD"),
    "reveal-group": ("group_reveal", "Reveal group choices", ""),
    "close-group": ("group_close", "Close the group round", ""),
}
COMMANDS = {
    **GROUP_COMMANDS,
    "secret-role": ("read_secret_role", "Read your initial role and knowledge", ""),
    "archive": ("archive_card", "Set aside a hand card in the hidden archive", "CARD"),
    "mix-archive": ("mix_archive", "Shuffle the archive into the chosen draw pile", ""),
    "insert-private": ("insert_private_draw", "Privately place a hand card in the chosen draw pile", "CARD DEPTH"),
    "disguise-swap": ("disguised_swap", "Make a private exchange", "SLOT SLOT"),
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


def execute_secret_command(session, command, args, draw_pile_id="main", *, choice=None):
    action, _, usage = COMMANDS[command]
    minimum = VARIABLE_CARD_COMMANDS.get(command)
    if (len(args) < minimum if minimum is not None else len(args) != len(usage.split())):
        raise ValueError(f"Use {command} {usage}.")
    if command in GROUP_COMMANDS:
        if command == "open-phases":
            return session.execute(action, mode="phase", size=int(args[0]))
        if command == "phase-cards":
            return session.execute(action, pile=int(args[0]) - 1)
        if command == "select-phases":
            return session.execute(action, pile=int(args[0]) - 1,
                                   indices=tuple(int(value) - 1 for value in args[1:]))
        if command == "pass-hands":
            return session.execute(action, direction=args[0])
        if command == "open-ballot":
            return session.execute(action, mode="ballot", ballot_kind=args[0], disclosure=args[1])
        if command == "vote":
            return session.execute(action, choice=args[0])
        if command == "open-selection":
            return session.execute(action, mode="table", size=int(args[0]))
        if command in {"submit-card", "submit-response", "select-cards"}:
            return session.execute(action, indices=tuple(int(value) - 1 for value in args))
        if command == "open-responses":
            size = int(args[0])
            if size < 2:
                raise ValueError("Choose at least two cards per response.")
            return session.execute(action, size=size)
        if command == "choose-response":
            return session.execute(action, response=int(args[0]) - 1)
        if command == "close-group":
            return session.execute(action, draw_pile_id=draw_pile_id)
        return session.execute(action)
    if command in {"blind-swap", "disguise-swap"}:
        slots = {"first": parse_slot(args[0]), "second": parse_slot(args[1])}
        if command == "disguise-swap":
            if choice not in {"swap", "keep"}:
                raise ValueError("Choose swap or keep.")
            slots["swap"] = choice == "swap"
        return session.execute(action, **slots)
    if command == "archive":
        return session.execute(action, card_index=int(args[0]) - 1)
    if command == "mix-archive":
        return session.execute(action, draw_pile_id=draw_pile_id)
    if command == "insert-private":
        return session.execute(action, card_index=int(args[0]) - 1, position=args[1], draw_pile_id=draw_pile_id)
    viewer = session.game.current_player_index
    if command == "secret-role":
        return session.execute(action, viewer=viewer)
    return session.execute(action, slot=parse_slot(args[0]), viewer=viewer)


def secret_command_enabled(game, action):
    if any(action == entry[0] for entry in GROUP_COMMANDS.values()):
        return True
    if action == "read_secret_role":
        return bool(game.secret_role_setup)
    if action in {"archive_card", "mix_archive"}:
        action = "secret_archive"
    return game.enable_special_actions and getattr(game, f"allow_{action}")
