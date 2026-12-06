"""Manual geometry for cards on the shared table."""
from uuid import uuid4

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


def set_part(game, number, name, x, y, width, height):
    require(bool(name.strip()) and len(name) <= 40, "Use a part name of 1 to 40 characters.")
    require(0 <= x < x + width <= 100 and 0 <= y < y + height <= 100,
            "The part must have positive area and fit within the 0 to 100 card coordinates.")
    entry = table_entry(game, number)
    geometry_state(game, entry).setdefault("parts", {})[name] = [x, y, width, height]
    return f"Defined part {name} on table card {number}."


def geometry_state(game, entry):
    card = card_instance(entry)
    return game.card_states.setdefault(card.instance_id, {})


def remove_part(game, number, name):
    entry = table_entry(game, number)
    state = card_state(game, entry["card"])
    require(name in state.get("parts", {}), "Choose a defined part.")
    del state["parts"][name]
    if state.get("active_area") == f"part:{name}":
        state.pop("active_area")
    return f"Removed part {name} from table card {number}."


def part_bounds(box, angle, part):
    """Transform card-local percentages into a rectangle on the table."""
    x, y, width, height = part
    if angle == 90:
        x, y, width, height = 100 - y - height, x, height, width
    elif angle == 180:
        x, y = 100 - x - width, 100 - y - height
    elif angle == 270:
        x, y, width, height = y, 100 - x - width, height, width
    left, top, right, bottom = box
    dx, dy = (right - left) / 100, (bottom - top) / 100
    return left + x * dx, top + y * dy, left + (x + width) * dx, top + (y + height) * dy


HALVES = {
    "top": (0, 0, 100, 50),
    "bottom": (0, 50, 100, 50),
    "left": (0, 0, 50, 100),
    "right": (50, 0, 50, 100),
}


def active_region(state):
    area = state.get("active_area", "all")
    if area.startswith("part:"):
        return state.get("parts", {}).get(area[5:])
    return HALVES.get(area)


def set_active_area(game, number, area):
    entry = table_entry(game, number)
    require(area == "all" or area in HALVES or
            (area.startswith("part:") and area[5:] in card_state(game, entry["card"]).get("parts", {})),
            "Choose all, top, bottom, left, right or part:NAME.")
    geometry_state(game, entry)["active_area"] = area
    return f"Set active area of table card {number} to {area}."


def intersect(first, second):
    left, top = max(first[0], second[0]), max(first[1], second[1])
    right, bottom = min(first[2], second[2]), min(first[3], second[3])
    return (left, top, right, bottom) if left < right and top < bottom else None


def subtract(box, cover):
    overlap = intersect(box, cover)
    if overlap is None:
        return (box,)
    left, top, right, bottom = box
    x1, y1, x2, y2 = overlap
    strips = ((left, top, right, y1), (left, y2, right, bottom),
              (left, y1, x1, y2), (x2, y1, right, y2))
    return tuple(rect for rect in strips if rect[0] < rect[2] and rect[1] < rect[3])


SPLAY_STEPS = {"left": (-30, 0), "right": (45, 0), "up": (0, -85)}


def splay_pile(game, direction, cards):
    require(direction in SPLAY_STEPS, "Choose left, right or up.")
    numbers = [int(value) for value in cards.split(",")]
    require(len(numbers) >= 2 and len(numbers) == len(set(numbers)),
            "Supply at least two distinct table cards in bottom-to-top order.")
    entries = [table_entry(game, number, visible=False) for number in numbers]
    group = uuid4().hex
    for order, entry in enumerate(entries):
        entry["splay"] = {"group": group, "order": order, "direction": direction}
    return f"Splayed pile {cards} {direction}."


def unsplay_pile(game, number):
    entry = table_entry(game, number, visible=False)
    require("splay" in entry, "Choose a card in a splayed pile.")
    group = entry["splay"]["group"]
    for member in game.table_cards:
        if member.get("splay", {}).get("group") == group:
            del member["splay"]
    return f"Cleared the splay for the pile containing table card {number}."


def card_layout(game):
    """Return visual bounds and drawing order by original table index."""
    entries = game.table_cards
    layout = {}
    groups = {}
    for index, entry in enumerate(entries):
        splay = entry.get("splay")
        if splay:
            groups.setdefault(splay["group"], []).append(index)
        box = card_bounds(entry.get("position", (0, index)), rotation(game, entry), entry.get("offset", (0, 0)))
        layout[index] = (box, (entry.get("layer", 0), index, 0))
    for group in groups.values():
        members = sorted(group, key=lambda index: entries[index]["splay"]["order"])
        anchor_index = members[-1]
        anchor = entries[anchor_index]
        x, y = anchor.get("offset", (0, 0))
        dx, dy = SPLAY_STEPS[anchor["splay"]["direction"]]
        for order, index in enumerate(members):
            depth = len(members) - 1 - order
            box = card_bounds(anchor["position"], rotation(game, entries[index]),
                              (x + depth * dx, y + depth * dy))
            layout[index] = (box, (anchor.get("layer", 0), anchor_index, order))
    return layout


def exposed_regions(box, covers):
    regions = (box,)
    for cover in covers:
        regions = tuple(piece for region in regions for piece in subtract(region, cover))
        if not regions:
            break
    return regions


def visible_parts(game, number):
    entry = table_entry(game, number, visible=False)
    if not entry.get("face_up", True):
        return f"Table card {number} is face down."
    layout = card_layout(game)
    box, order = layout[number - 1]
    covers = [bounds for bounds, layer in layout.values() if layer > order]
    angle = rotation(game, entry)
    state = card_state(game, entry["card"])
    active = active_region(state)
    active_box = part_bounds(box, angle, active) if active else box
    names = []
    for name, part in state.get("parts", {}).items():
        bounds = intersect(part_bounds(box, angle, part), active_box)
        if bounds and exposed_regions(bounds, covers):
            names.append(name)
    return f"Table card {number}: {len(names)} visible active part(s)" + (
        f" ({', '.join(names)})" if names else ".")
