"""Validated optional starting hand sizes per player."""


def normalize_initial_hand_counts(enabled, counts, player_count):
    if type(enabled) is not bool:
        raise ValueError("enable_individual_initial_hands must be true or false")
    if not isinstance(counts, list) or any(type(count) is not int or count < 0 for count in counts):
        raise ValueError("Initial hand counts must be nonnegative integers.")
    if enabled and len(counts) != player_count:
        raise ValueError("Choose one starting hand count per player.")
    return list(counts)


def initial_hand_sizes(game, default_count):
    counts = normalize_initial_hand_counts(game.enable_individual_initial_hands,
                                           game.initial_hand_counts, len(game.players))
    return counts if game.enable_individual_initial_hands else [default_count] * len(game.players)
