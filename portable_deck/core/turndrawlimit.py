"""One optional draw budget shared by the current turn's draw sources."""
from .actionerrors import ActionValidationError


def validate_turn_draw_limit(enabled, maximum):
    if type(enabled) is not bool:
        raise ValueError("enable_turn_draw_limit must be true or false")
    if type(maximum) is not int or maximum < 0:
        raise ValueError("The turn draw limit must be a nonnegative whole number.")


def normalize_individual_draw_limits(enabled, limits, player_count):
    if type(enabled) is not bool:
        raise ValueError("enable_individual_draw_limits must be true or false")
    if (not isinstance(limits, list)
            or any(limit is not None and (type(limit) is not int or limit < 0) for limit in limits)):
        raise ValueError("Individual draw limits must be nonnegative whole numbers or null for the common limit.")
    if enabled and len(limits) != player_count:
        raise ValueError("Choose one draw limit or common-limit entry per player.")
    return list(limits)


def effective_turn_draw_limit(game, player=None):
    if not game.enable_turn_draw_limit:
        return None
    player = game.current_player_index if player is None else player
    if type(player) is not int or not 0 <= player < len(game.players):
        raise ValueError("Choose an existing player for the draw limit.")
    if game.enable_individual_draw_limits:
        override = game.individual_draw_limits[player]
        if override is not None:
            return override
    return game.turn_draw_limit


def turn_draws_used(game):
    return game.cards_drawn_this_turn + game.discard_draws_this_turn


def remaining_turn_draws(game):
    if not game.enable_turn_draw_limit:
        return None
    return max(0, effective_turn_draw_limit(game) - turn_draws_used(game))


def validate_draw_after_play(enabled):
    if type(enabled) is not bool:
        raise ValueError("block_draw_after_play must be true or false")


def drawing_closed(game):
    return game.block_draw_after_play and game.cards_played_this_turn > 0


def turn_draw_limit_error(game, count=1):
    if drawing_closed(game):
        return ActionValidationError("draw_after_play_blocked", "Drawing is closed after playing a card this turn.")
    remaining = remaining_turn_draws(game)
    if remaining is not None and count > remaining:
        return ActionValidationError("draw_limit_exceeded",
            f"The turn draw limit is {effective_turn_draw_limit(game)}; {turn_draws_used(game)} cards "
            f"have already been drawn. Only {remaining} draws remain this turn.")
    return None
