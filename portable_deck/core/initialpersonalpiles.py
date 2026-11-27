"""Initial personal-pile distribution, independent of interfaces."""


def normalize_initial_personal_piles(enabled, setup, counts):
    if type(enabled) is not bool:
        raise ValueError("enable_initial_personal_piles must be true or false")
    if not isinstance(setup, list):
        raise ValueError("Initial personal piles must be a list.")
    result, seen = [], set()
    for entry in setup:
        if not isinstance(entry, dict) or set(entry) != {"owner", "pile", "count", "source"}:
            raise ValueError("Initial personal piles need owner, pile, count and source.")
        owner, pile, count, source = (entry[key] for key in ("owner", "pile", "count", "source"))
        if (type(owner) is not int or not 0 <= owner < len(counts)
                or type(pile) is not int or not 0 <= pile < counts[owner]):
            raise ValueError("Choose an existing personal pile for initial cards.")
        if (owner, pile) in seen:
            raise ValueError("Each personal pile may have only one initial source.")
        if type(count) is not int or count < 0 or not isinstance(source, str) or not source.strip():
            raise ValueError("Initial personal piles need a nonnegative count and a draw source ID.")
        seen.add((owner, pile))
        result.append(dict(entry))
    return sorted(result, key=lambda entry: (entry["owner"], entry["pile"]))


def active_initial_personal_piles(game):
    setup = normalize_initial_personal_piles(game.enable_initial_personal_piles,
                                             game.initial_personal_piles, game.personal_pile_counts)
    return setup if game.enable_initial_personal_piles and game.enable_personal_piles and game.enable_table else []


def populate_personal_piles(game):
    for entry in active_initial_personal_piles(game):
        if not entry["count"]:
            continue
        cards = game.draw_piles.get(entry["source"]).cards
        target = game.personal_piles[entry["owner"]][entry["pile"]]
        rule = game.personal_pile_settings[entry["owner"]][entry["pile"]]
        dealt = cards[:entry["count"]]
        del cards[:entry["count"]]
        if rule["ordered"] and rule["order_by"] == "time" and rule["new_card"] == "bottom":
            dealt.reverse()
        target.extend(dealt)
        if rule["ordered"] and rule["order_by"] == "size":
            target.sort(key=game.personal_card_sort_key, reverse=rule["size_order"] == "down")
