"""Manual operations on public table objects."""
from .actionerrors import ActionValidationError
from .cardinstance import CardDefinition, CardInstance


def require(condition, message):
    if not condition:
        raise ActionValidationError("table_operation_unavailable", message)


def table_entry(game, number, *, visible=True):
    require(game.enable_table and game._valid_table_card_index(number - 1),
            "Choose a valid table card number.")
    entry = game.table_cards[number - 1]
    require(not visible or entry.get("face_up", True), "Choose a face-up table card.")
    return entry


def card_instance(entry):
    card = entry["card"]
    if not isinstance(card, CardInstance):
        card = entry["card"] = CardInstance(CardDefinition(card))
    return card


def card_state(game, card):
    return game.card_states.get(getattr(card, "instance_id", None), {})


def inspect_card(game, number):
    from .tablegeometry import rotation

    entry = table_entry(game, number, visible=False)
    row, column = entry["position"]
    label = describe_card(game, entry["card"]) if entry.get("face_up", True) else "Face down"
    x, y = entry.get("offset", (0, 0))
    state = card_state(game, entry["card"]) if entry.get("face_up", True) else {}
    parts = state.get("parts", {})
    details = "; ".join(f"{name} {tuple(bounds)}" for name, bounds in parts.items())
    suffix = f"; parts: {details}" if details else ""
    if state.get("active_area", "all") != "all":
        suffix += f"; active: {state['active_area']}"
    return (f"{label} (row {row + 1}, column {column + 1}, rotation {rotation(game, entry)} degrees, "
            f"offset {x}, {y}, layer {entry.get('layer', 0)}){suffix}")


def describe_card(game, card):
    details = card_state(game, card)
    label = str(card)
    options = []
    owner = details.get("owner")
    controller = details.get("controller")
    if owner is not None:
        options.append(f"owner: {game.players[owner].name}")
    if controller is not None:
        options.append(f"control: {game.players[controller].name}")
    if "generated" in details:
        options.append(details["generated"])
    return f"{label} [{', '.join(options)}]" if options else label


def put_on_table(game, card):
    require(game.enable_table, "The table is disabled.")
    position = game.default_table_position()
    require(position is not None and tuple(position) in game.available_table_positions(), "There is no space on the table.")
    remember_owner(game, card, game.current_player_index)
    game.table_cards.append({"player": game.players[game.current_player_index].name,
                             "card": card, "position": list(position), "face_up": True})


def create_token(game, name):
    require(bool(name.strip()), "Enter a token name.")
    token = CardInstance(CardDefinition(name))
    put_on_table(game, token)
    game.card_states[token.instance_id]["generated"] = "token"
    return f"Created token {name}."


def copy_card(game, number):
    source = card_instance(table_entry(game, number))
    clone = CardInstance(source.definition)
    put_on_table(game, clone)
    game.card_states[clone.instance_id]["generated"] = "copy"
    return f"Created a copy of {source}."


def remove_object(game, number):
    card = table_entry(game, number)["card"]
    details = card_state(game, card)
    require("generated" in details, "Choose a generated token or copy.")
    require(not details.get("attachments"), "This saved object still contains attached cards.")
    game.table_cards.pop(number - 1)
    del game.card_states[card.instance_id]
    return f"Removed {details['generated']} {card}."


def remember_owner(game, card, seat):
    if isinstance(card, CardInstance):
        details = game.card_states.setdefault(card.instance_id, {})
        details.setdefault("owner", seat)


def change_control(game, number, seat):
    require(seat - 1 in game.active_player_indices(), "Choose an active player.")
    entry = table_entry(game, number)
    card = card_instance(entry)
    previous = next((index for index, player in enumerate(game.players)
                     if player.name == entry["player"]), None)
    remember_owner(game, card, previous)
    game.card_states[card.instance_id]["controller"] = seat - 1
    return f"{game.players[seat - 1].name} now controls {card}."


def return_control(game, number):
    entry = table_entry(game, number)
    owner = card_state(game, entry["card"]).get("owner")
    require(owner is not None, "This card has no recorded owner.")
    return change_control(game, number, owner + 1)


TURN_COUNTS = ("cards_drawn_this_turn", "discard_draws_this_turn", "cards_played_this_turn")


def begin_reaction(game, seat):
    require(game.reaction_turn is None, "A reaction is already in progress.")
    require(not game.pending_point_request and not game.pending_pot_withdrawal,
            "Complete pending confirmations first.")
    reactor = seat - 1
    require(reactor in game.active_player_indices() and reactor != game.current_player_index,
            "Choose a different active player.")
    game.reaction_turn = {"player": game.current_player_index,
                          "counts": {key: getattr(game, key) for key in TURN_COUNTS}}
    game.current_player_index = reactor
    for key in TURN_COUNTS:
        setattr(game, key, 0)
    return f"{game.players[reactor].name} may react."


def end_reaction(game):
    saved = game.reaction_turn
    require(saved is not None, "No reaction is in progress.")
    game.current_player_index = saved["player"]
    for key, value in saved["counts"].items():
        setattr(game, key, value)
    game.reaction_turn = None
    return f"{game.players[game.current_player_index].name} resumes the turn."
