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


def card_bounds(position, angle):
    row, column = position
    width, height = (HEIGHT, WIDTH) if angle % 180 else (WIDTH, HEIGHT)
    x, y = column * PITCH, row * PITCH
    return x - width / 2, y - height / 2, x + width / 2, y + height / 2
