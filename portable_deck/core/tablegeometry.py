"""Manual geometry for cards on the shared table."""
from .tableobjects import card_instance, card_state, require, table_entry

WIDTH = 100
HEIGHT = 140
PITCH = 160


def rotation(game, entry):
    return card_state(game, entry["card"]).get("rotation", 0)


def rotate_card(game, number, degrees):
    require(degrees in (0, 90, 180, 270), "Choose 0, 90, 180 or 270 degrees.")
    entry = table_entry(game, number, visible=False)
    card = card_instance(entry)
    game.card_states.setdefault(card.instance_id, {})["rotation"] = degrees
    return f"Set table card {number} rotation to {degrees} degrees clockwise."


def card_bounds(position, angle, offset=(0, 0)):
    row, column = position
    width, height = (HEIGHT, WIDTH) if angle % 180 else (WIDTH, HEIGHT)
    x, y = column * PITCH + offset[0], row * PITCH + offset[1]
    return x - width / 2, y - height / 2, x + width / 2, y + height / 2


def place_card(game, number, x, y, layer):
    require(all(-1000 <= value <= 1000 for value in (x, y, layer)),
            "Use offsets and a layer between -1000 and 1000.")
    entry = table_entry(game, number, visible=False)
    entry["offset"] = [x, y]
    entry["layer"] = layer
    return f"Placed table card {number} at offset ({x}, {y}), layer {layer}."
