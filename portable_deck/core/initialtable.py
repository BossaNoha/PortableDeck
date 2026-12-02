"""Optional initial table cards, their positions and facing, without clients."""
import copy


def validate_initial_table(enabled, count, source):
    if type(enabled) is not bool:
        raise ValueError("enable_initial_table_cards must be true or false")
    if type(count) is not int or count < 0:
        raise ValueError("Initial table card count must be a nonnegative integer.")
    if not isinstance(source, str) or not source.strip():
        raise ValueError("Choose an initial table draw source ID.")


def initial_table_count(game):
    validate_initial_table(game.enable_initial_table_cards, game.initial_table_card_count, game.initial_table_source)
    return game.initial_table_card_count if game.enable_initial_table_cards and game.enable_table else 0


def normalize_initial_table_sources(enabled, sources, count):
    if type(enabled) is not bool:
        raise ValueError("enable_initial_table_sources must be true or false")
    if (not isinstance(sources, list)
            or any(not isinstance(source, str) or not source.strip() or source != source.strip() for source in sources)):
        raise ValueError("Initial table sources must be a list of nonempty draw pile IDs.")
    if enabled and len(sources) != count:
        raise ValueError("Choose one draw source for each initial table card.")
    return list(sources)


def initial_table_draw_sources(game):
    sources = normalize_initial_table_sources(game.enable_initial_table_sources,
                                             game.initial_table_sources, game.initial_table_card_count)
    count = initial_table_count(game)
    return sources[:count] if game.enable_initial_table_sources else [game.initial_table_source] * count


def validate_custom_table_sources(game):
    if not game.enable_initial_table_sources:
        return
    entries = {entry["id"]: entry for entry in game.draw_pile_setup} if game.enable_draw_pile_setup else {}
    for source in initial_table_draw_sources(game):
        if source == "main":
            continue
        if source not in entries:
            raise ValueError(f"Unknown initial table card source: {source}")
        if entries[source]["owner"] is not None:
            raise ValueError("Initial shared table cards require shared draw sources.")


def normalize_initial_table_layout(enabled, layout, count):
    if type(enabled) is not bool:
        raise ValueError("enable_initial_table_layout must be true or false")
    if not isinstance(layout, list):
        raise ValueError("Initial table layout must be a list.")
    result, occupied = [], set()
    for entry in layout:
        if not isinstance(entry, dict) or set(entry) != {"position", "face_up"}:
            raise ValueError("Each initial table slot needs a position and face_up flag.")
        position = entry["position"]
        if (not isinstance(position, list) or len(position) != 2
                or any(type(value) is not int or value < 0 for value in position)
                or type(entry["face_up"]) is not bool):
            raise ValueError("Initial table positions need nonnegative integer rows/columns and boolean facing.")
        if tuple(position) in occupied:
            raise ValueError("Initial table cards must have distinct positions.")
        occupied.add(tuple(position))
        result.append(dict(position=list(position), face_up=entry["face_up"]))
    if enabled and len(result) != count:
        raise ValueError("Choose one layout slot for each initial table card.")
    return result


def parse_initial_table_layout(text):
    """Shared human-facing format: one-based ROW COLUMN up|down, one card per line."""
    result = []
    for number, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        parts = line.split()
        try:
            if len(parts) != 3 or parts[2].lower() not in {"up", "down"}:
                raise ValueError()
            row, column = int(parts[0]), int(parts[1])
            if row < 1 or column < 1:
                raise ValueError()
        except ValueError as error:
            raise ValueError(f"Layout line {number}: use ROW COLUMN up|down; row and column start at 1.") from error
        result.append(dict(position=[row - 1, column - 1], face_up=parts[2].lower() == "up"))
    return result


def validate_custom_table_geometry(game):
    layout = normalize_initial_table_layout(game.enable_initial_table_layout,
                                           game.initial_table_layout, game.initial_table_card_count)
    if not (initial_table_count(game) and game.enable_initial_table_layout):
        return
    for entry in layout:
        position = entry["position"]
        if (not game.within_table_limits(position)
                or (game.allow_play_in_front_of_players and position[0] >= len(game.players))):
            raise ValueError("An initial table position is outside the table limits or player rows.")


def initial_table_positions(game):
    validate_custom_table_geometry(game)
    count = initial_table_count(game)
    if not count:
        return []
    if game.enable_initial_table_layout:
        positions = [list(entry["position"]) for entry in game.initial_table_layout]
        occupied = {tuple(entry["position"]) for entry in game.table_cards}
        if any(tuple(position) in occupied for position in positions):
            raise ValueError("An initial table position is already occupied.")
        return positions
    probe = copy.copy(game)
    probe.table_cards = [dict(entry) for entry in game.table_cards]
    result = []
    for _ in range(count):
        position = probe.default_table_position()
        if position is None:
            raise ValueError("Initial cards do not fit within the table limits.")
        result.append(list(position))
        probe.table_cards.append({"position": list(position)})
    return result


def populate_initial_table(game):
    positions = initial_table_positions(game)
    if not positions:
        return
    sources = initial_table_draw_sources(game)
    # Validate combined demand before consuming any source, including repeated IDs.
    from collections import Counter
    demand = Counter(sources)
    metadata = {pile.id: pile for pile in game.draw_piles.view()}
    for source, count in demand.items():
        if source not in metadata or metadata[source].owner is not None:
            raise ValueError("Initial table cards require existing shared draw sources.")
        if len(game.draw_piles.get(source).cards) < count:
            raise ValueError(f"Draw pile {source} has too few cards for initial table placement.")
    for index, (position, source) in enumerate(zip(positions, sources)):
        card = game.draw_piles.get(source).draw_card()
        face_up = game.initial_table_layout[index]["face_up"] if game.enable_initial_table_layout else True
        game.table_cards.append(dict(player="Setup", card=card, face_up=face_up, position=position))
