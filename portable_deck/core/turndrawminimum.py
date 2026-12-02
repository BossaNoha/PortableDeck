"""Optional minimum number of draws required before an active player ends a turn."""
from .actionerrors import ActionValidationError
from .turndrawlimit import turn_draws_used


def validate_turn_draw_minimum(enabled, minimum):
    if type(enabled) is not bool:
        raise ValueError("enable_turn_draw_minimum must be true or false")
    if type(minimum) is not int or minimum < 0:
        raise ValueError("The turn draw minimum must be a nonnegative whole number.")


def normalize_individual_draw_minimums(enabled, minimums, player_count):
    if type(enabled) is not bool:
        raise ValueError("enable_individual_draw_minimums must be true or false")
    if (not isinstance(minimums, list)
            or any(value is not None and (type(value) is not int or value < 0) for value in minimums)):
        raise ValueError("Individual draw minimums must be nonnegative whole numbers or null for the common minimum.")
    if enabled and len(minimums) != player_count:
        raise ValueError("Choose one draw minimum or common-minimum entry per player.")
    return list(minimums)


def effective_turn_draw_minimum(game, player=None):
    if not game.enable_turn_draw_minimum:
        return None
    player = game.current_player_index if player is None else player
    if type(player) is not int or not 0 <= player < len(game.players):
        raise ValueError("Choose an existing player for the draw minimum.")
    if game.enable_individual_draw_minimums:
        override = game.individual_draw_minimums[player]
        if override is not None:
            return override
    return game.turn_draw_minimum


def validate_draw_bounds(enabled, minimum, maximum_enabled, maximum, overrides_enabled, overrides, player_count,
                         minimums_enabled=False, minimums=None):
    validate_turn_draw_minimum(enabled, minimum)
    minimums = normalize_individual_draw_minimums(minimums_enabled, [] if minimums is None else minimums, player_count)
    if enabled and maximum_enabled:
        for player in range(player_count):
            limit = overrides[player] if overrides_enabled and overrides[player] is not None else maximum
            required = minimums[player] if minimums_enabled and minimums[player] is not None else minimum
            if required > limit:
                raise ValueError("The turn draw minimum cannot exceed any player's effective draw maximum.")


def validate_empty_draw_waiver(enabled):
    if type(enabled) is not bool:
        raise ValueError("waive_draw_minimum_when_empty must be true or false")


def has_draw_supply(game):
    """Inspect reachable sources without drawing, recycling or checking turn-end actions."""
    from .turndrawlimit import drawing_closed
    if drawing_closed(game):
        return False
    from .drawpiles import draw_pile_options
    from .drawrecycling import draw_capacity, recyclable_card_count
    for pile in draw_pile_options(game):
        if draw_capacity(game, pile.id):
            return True
        if game.enable_discard_pile and game.allow_recycle_discard_to_deck:
            try:
                if recyclable_card_count(game, pile.id):
                    return True
            except ActionValidationError:
                # This source has no usable recycling link for the current player.
                pass
    return bool(game.enable_discard_pile and game.allow_draw_from_discard
                and any(cards for _, cards in game.all_discard_piles()))


def draw_minimum_waived(game):
    return bool(game.waive_draw_minimum_when_empty and missing_turn_draws(game)
                and not has_draw_supply(game))


def missing_turn_draws(game):
    if not game.enable_turn_draw_minimum or game.current_player_index not in game.active_player_indices():
        return 0
    return max(0, effective_turn_draw_minimum(game) - turn_draws_used(game))


def end_turn_draw_minimum_error(game):
    missing = missing_turn_draws(game)
    if missing and not draw_minimum_waived(game):
        return ActionValidationError("draw_minimum_not_met",
            f"Draw at least {missing} more cards before ending the turn "
            f"(minimum {effective_turn_draw_minimum(game)}; drawn {turn_draws_used(game)}).")
    return None
