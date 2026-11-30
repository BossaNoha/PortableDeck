"""Validated optional starting hand sizes per player."""


def normalize_initial_hand_counts(enabled, counts, player_count):
    if type(enabled) is not bool:
        raise ValueError("enable_individual_initial_hands must be true or false")
    if not isinstance(counts, list) or any(type(count) is not int or count < 0 for count in counts):
        raise ValueError("Initial hand counts must be nonnegative integers.")
    if enabled and len(counts) != player_count:
        raise ValueError("Choose one starting hand count per player.")
    return list(counts)


def validate_starter_extra_cards(count):
    if type(count) is not int or count < 0:
        raise ValueError("Starting player extra cards must be a nonnegative integer.")


def initial_hand_sizes(game, default_count, starting_player=None):
    counts = normalize_initial_hand_counts(game.enable_individual_initial_hands,
                                           game.initial_hand_counts, len(game.players))
    sizes = counts if game.enable_individual_initial_hands else [default_count] * len(game.players)
    validate_starter_extra_cards(game.starting_player_extra_cards)
    if starting_player is not None:
        from .startingplayer import validate_starting_player
        validate_starting_player("chosen", starting_player, len(game.players))
        sizes[starting_player] += game.starting_player_extra_cards
    return sizes
