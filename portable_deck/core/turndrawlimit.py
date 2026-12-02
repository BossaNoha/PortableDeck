"""One optional draw budget shared by the current turn's draw sources."""
from .actionerrors import ActionValidationError


def validate_turn_draw_limit(enabled, maximum):
    if type(enabled) is not bool:
        raise ValueError("enable_turn_draw_limit must be true or false")
    if type(maximum) is not int or maximum < 0:
        raise ValueError("The turn draw limit must be a nonnegative whole number.")


def turn_draws_used(game):
    return game.cards_drawn_this_turn + game.discard_draws_this_turn


def remaining_turn_draws(game):
    if not game.enable_turn_draw_limit:
        return None
    return max(0, game.turn_draw_limit - turn_draws_used(game))


def turn_draw_limit_error(game, count=1):
    remaining = remaining_turn_draws(game)
    if remaining is not None and count > remaining:
        return ActionValidationError("draw_limit_exceeded",
            f"The turn draw limit is {game.turn_draw_limit}; {turn_draws_used(game)} cards "
            f"have already been drawn. Only {remaining} draws remain this turn.")
    return None
