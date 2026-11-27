"""Initial shared discard cards, independent of interfaces."""


def normalize_initial_discards(enabled, setup, pile_count):
    if type(enabled) is not bool:
        raise ValueError("enable_initial_discard_piles must be true or false")
    if not isinstance(setup, list):
        raise ValueError("Initial discard piles must be a list.")
    result, seen = [], set()
    for entry in setup:
        if not isinstance(entry, dict) or set(entry) != {"pile", "count", "source"}:
            raise ValueError("Initial discard piles need pile, count and source.")
        pile, count, source = (entry[key] for key in ("pile", "count", "source"))
        if type(pile) is not int or not 0 <= pile < pile_count:
            raise ValueError("Choose an existing shared discard pile.")
        if pile in seen:
            raise ValueError("Each discard pile may have only one initial source.")
        if type(count) is not int or count < 0 or not isinstance(source, str) or not source.strip():
            raise ValueError("Initial discard piles need a nonnegative count and a draw source ID.")
        seen.add(pile)
        result.append(dict(entry))
    return sorted(result, key=lambda entry: entry["pile"])


def active_initial_discards(game):
    setup = normalize_initial_discards(game.enable_initial_discard_piles,
                                       game.initial_discard_piles, game.shared_discard_pile_count)
    return setup if game.enable_initial_discard_piles and game.enable_discard_pile else []


def populate_initial_discards(game):
    for entry in active_initial_discards(game):
        if not entry["count"]:
            continue
        cards = game.draw_piles.get(entry["source"]).cards
        game.discard_piles[entry["pile"]].extend(cards[:entry["count"]])
        del cards[:entry["count"]]
