"""Explicit links, containment and distances between table objects."""
from .tablegeometry import geometry_state
from .tableobjects import card_instance, card_state, require, table_entry


def relate(game, source, target, kind, value=None):
    require(source != target, "Choose two different table objects.")
    require(kind in ("link", "in", "distance"), "Choose link, in or distance.")
    first = table_entry(game, source, visible=False)
    second = table_entry(game, target, visible=False)
    if kind == "link":
        value = "open" if value is None else value
        require(value in ("open", "blocked"), "Choose open or blocked for a link.")
    elif kind == "in":
        require(value is None, "Containment takes no extra value.")
    else:
        require(value is not None, "Supply a nonnegative integer distance.")
        value = int(value)
        require(value >= 0, "Supply a nonnegative integer distance.")
    target_id = card_instance(second).instance_id
    geometry_state(game, first).setdefault("relations", {}).setdefault(target_id, {})[kind] = value
    return f"Set {kind} from table object {source} to {target}" + (
        f" ({value})." if value is not None else ".")


def remove_relation(game, source, target, kind):
    first = table_entry(game, source, visible=False)
    second = table_entry(game, target, visible=False)
    relations = card_state(game, first["card"]).get("relations", {})
    target_id = getattr(second["card"], "instance_id", None)
    kinds = relations.get(target_id, {})
    require(kind in kinds, "Choose an existing relation from source to target.")
    del kinds[kind]
    if not kinds:
        del relations[target_id]
    return f"Removed {kind} from table object {source} to {target}."


def describe_relations(game, number=None):
    require(game.enable_table, "The table is disabled.")
    if number is not None:
        table_entry(game, number, visible=False)
    positions = {entry["card"].instance_id: index for index, entry in enumerate(game.table_cards, 1)
                 if hasattr(entry["card"], "instance_id")}
    descriptions = []
    for source, entry in enumerate(game.table_cards, 1):
        state = card_state(game, entry["card"])
        for target_id, kinds in state.get("relations", {}).items():
            target = positions.get(target_id)
            if target is None or (number is not None and number not in (source, target)):
                continue
            for kind, value in kinds.items():
                detail = f" ({value})" if value is not None else ""
                descriptions.append(f"#{source} -> #{target}: {kind}{detail}")
    return "\n".join(descriptions) or "No spatial relations."
