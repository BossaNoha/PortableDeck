"""Manual operations on public table objects."""
from uuid import uuid4

from .actionerrors import ActionValidationError
from .cardinstance import CardDefinition, CardInstance


def require(condition, message):
    if not condition:
        raise ActionValidationError("table_operation_unavailable", message)


def table_entry(game, number):
    require(game.enable_table and game._valid_table_card_index(number - 1),
            "Choose a valid table card number.")
    entry = game.table_cards[number - 1]
    require(entry.get("face_up", True), "Choose a face-up table card.")
    return entry


def card_instance(entry):
    card = entry["card"]
    if not isinstance(card, CardInstance):
        card = entry["card"] = CardInstance(CardDefinition(card))
    return card


def card_state(game, card):
    return game.card_states.get(getattr(card, "instance_id", None), {})


def inspect_card(game, number):
    entry = table_entry(game, number)
    row, column = entry["position"]
    return f"{describe_card(game, entry['card'])} (row {row + 1}, column {column + 1})"


def describe_card(game, card):
    details = card_state(game, card)
    label = details.get("face", str(card))
    status = details.get("status", "")
    markers = details.get("markers", [])
    counters = details.get("counters", {})
    options = [value for value in (status, ", ".join(markers)) if value]
    options.extend(f"{name}={amount}" for name, amount in counters.items())
    owner = details.get("owner")
    controller = details.get("controller")
    if owner is not None:
        options.append(f"owner: {game.players[owner].name}")
    if controller is not None:
        options.append(f"control: {game.players[controller].name}")
    if "generated" in details:
        options.append(details["generated"])
    attachments = details.get("attachments", [])
    options.extend(f"{index}: {item}" for index, item in enumerate(attachments, 1))
    return f"{label} [{', '.join(options)}]" if options else label


def face_art(game, card):
    details = card_state(game, card)
    if "face" in details:
        return details["faces"].get(details["face"], "")
    return card.definition.image if isinstance(card, CardInstance) else ""


def add_face(game, number, name, image=""):
    entry = table_entry(game, number)
    require(bool(name.strip()) and name != str(entry["card"]), "Enter a distinct face name.")
    card = card_instance(entry)
    details = game.card_states.setdefault(card.instance_id, {})
    faces = details.setdefault("faces", {})
    require(name not in faces, "This face already exists.")
    faces[name] = image
    return f"Added face {name} to {card}."


def set_face(game, number, name):
    entry = table_entry(game, number)
    card = entry["card"]
    details = card_state(game, card)
    require(name == str(card) or name in details.get("faces", {}), "Choose a defined face.")
    require(isinstance(card, CardInstance), "Add an alternate face first.")
    details = game.card_states.setdefault(card.instance_id, {})
    if name == str(card):
        details.pop("face", None)
    else:
        details["face"] = name
    return f"{card} changed its active face to {name}."


def set_status(game, number, status):
    require(status in {"ready", "exhausted"}, "Choose ready or exhausted.")
    card = card_instance(table_entry(game, number))
    game.card_states.setdefault(card.instance_id, {})["status"] = status
    return f"{card} is {status}."


def set_marker(game, number, name, mode):
    require(bool(name.strip()) and mode in {"add", "remove"}, "Name a marker and choose add or remove.")
    card = card_instance(table_entry(game, number))
    markers = game.card_states.setdefault(card.instance_id, {}).setdefault("markers", [])
    if mode == "add" and name not in markers:
        markers.append(name)
    if mode == "remove" and name in markers:
        markers.remove(name)
    return f"{card}: {mode} marker {name}."


def set_counter(game, number, name, amount):
    require(bool(name.strip()), "Enter a counter name.")
    card = card_instance(table_entry(game, number))
    counters = game.card_states.setdefault(card.instance_id, {}).setdefault("counters", {})
    if amount == 0:
        counters.pop(name, None)
    else:
        counters[name] = amount
    return f"{card}: counter {name} set to {amount}."


def put_on_table(game, card):
    require(game.enable_table, "The table is disabled.")
    position = game.default_table_position()
    require(position is not None and tuple(position) in game.available_table_positions(), "There is no space on the table.")
    remember_owner(game, card, game.current_player_index)
    game.table_cards.append({"player": game.players[game.current_player_index].name,
                             "card": card, "position": list(position), "face_up": True})


def attach_card(game, child_number, host_number):
    require(child_number != host_number, "Choose different cards.")
    child = card_instance(table_entry(game, child_number))
    host = card_instance(table_entry(game, host_number))
    game.table_cards.pop(child_number - 1)
    game.card_states.setdefault(host.instance_id, {}).setdefault("attachments", []).append(child)
    return f"Attached {child} to {host}."


def attach_marker(game, host_number, name):
    require(bool(name.strip()), "Enter a token name.")
    host = card_instance(table_entry(game, host_number))
    game.card_states.setdefault(host.instance_id, {}).setdefault("attachments", []).append(name)
    return f"Attached token {name} to {host}."


def detach(game, host_number, attachment_number):
    host = table_entry(game, host_number)["card"]
    attachments = card_state(game, host).get("attachments", [])
    require(1 <= attachment_number <= len(attachments), "Choose an existing attachment number.")
    child = attachments[attachment_number - 1]
    if isinstance(child, CardInstance):
        put_on_table(game, child)
    attachments.pop(attachment_number - 1)
    return f"Detached {child} from {host}."


def create_token(game, name):
    require(bool(name.strip()), "Enter a token name.")
    token = CardInstance(CardDefinition(name))
    put_on_table(game, token)
    game.card_states[token.instance_id]["generated"] = "token"
    return f"Created token {name}."


def copy_card(game, number):
    source = card_instance(table_entry(game, number))
    clone = CardInstance(source.definition)
    details = card_state(game, source)
    put_on_table(game, clone)
    copied = {"generated": "copy"}
    if "faces" in details:
        copied["faces"] = details["faces"].copy()
    if "face" in details:
        copied["face"] = details["face"]
    game.card_states[clone.instance_id].update(copied)
    return f"Created a copy of {source}."


def remove_object(game, number):
    card = table_entry(game, number)["card"]
    details = card_state(game, card)
    require("generated" in details, "Choose a generated token or copy.")
    require(not details.get("attachments"), "Detach the object's attachments first.")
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


def queue_effect(game, label, target=None):
    require(bool(label.strip()), "Enter an effect description.")
    card = card_instance(table_entry(game, target)) if target is not None else None
    game.reaction_queue.append({"id": uuid4().hex, "label": label,
                                "target": card.instance_id if card is not None else None})
    return f"Queued effect: {label}."


def effect_text(game, effect):
    if effect["target"] is None:
        return effect["label"]
    for number, entry in enumerate(game.table_cards, 1):
        if (entry.get("face_up", True)
                and getattr(entry["card"], "instance_id", None) == effect["target"]):
            return f"{effect['label']} targets table card {number} ({describe_card(game, entry['card'])})"
    return f"{effect['label']} (target unavailable on the public table)"


def list_effects(game):
    return "\n".join(f"{index}. {effect_text(game, item)}"
                      for index, item in enumerate(game.reaction_queue, 1)) or "No effects queued."


def finish_effect(game, number, disposition):
    require(disposition in {"resolve", "cancel"}, "Choose resolve or cancel.")
    require(1 <= number <= len(game.reaction_queue), "Choose a queued effect number.")
    effect = game.reaction_queue.pop(number - 1)
    verb = "Resolved" if disposition == "resolve" else "Cancelled"
    return f"{verb} effect: {effect_text(game, effect)}."
