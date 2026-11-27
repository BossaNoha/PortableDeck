"""Optional initial face-up table cards, without interface dependencies."""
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


def initial_table_positions(game):
    count = initial_table_count(game)
    if not count:
        return []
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
    cards = game.draw_piles.get(game.initial_table_source).cards
    for position, card in zip(positions, cards):
        game.table_cards.append(dict(player="Setup", card=card, face_up=True, position=position))
    del cards[:len(positions)]
