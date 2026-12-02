"""Optional minimum number of draws required before an active player ends a turn."""
from .actionerrors import ActionValidationError
from .turndrawlimit import turn_draws_used


def validate_turn_draw_minimum(enabled, minimum):
    if type(enabled) is not bool:
        raise ValueError("enable_turn_draw_minimum must be true or false")
    if type(minimum) is not int or minimum < 0:
        raise ValueError("The turn draw minimum must be a nonnegative whole number.")


def validate_draw_bounds(enabled, minimum, maximum_enabled, maximum, overrides_enabled, overrides, player_count):
    validate_turn_draw_minimum(enabled, minimum)
    if enabled and maximum_enabled:
        for player in range(player_count):
            limit = overrides[player] if overrides_enabled and overrides[player] is not None else maximum
            if minimum > limit:
                raise ValueError("The turn draw minimum cannot exceed any player's effective draw maximum.")


def missing_turn_draws(game):
    if not game.enable_turn_draw_minimum or game.current_player_index not in game.active_player_indices():
        return 0
    return max(0, game.turn_draw_minimum - turn_draws_used(game))


def end_turn_draw_minimum_error(game):
    missing = missing_turn_draws(game)
    if missing:
        return ActionValidationError("draw_minimum_not_met",
            f"Draw at least {missing} more cards before ending the turn "
            f"(minimum {game.turn_draw_minimum}; drawn {turn_draws_used(game)}).")
    return None
