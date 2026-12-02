"""Optional shared per-turn budget for cards played from the current hand."""
from .actionerrors import ActionValidationError

PLAY_ACTIONS = frozenset({"play_card", "play_cards", "play_at_position", "play_face_down",
                          "play_personal_pile", "swap_table_card"})


def validate_turn_play_limit(enabled, maximum):
    if type(enabled) is not bool:
        raise ValueError("enable_turn_play_limit must be true or false")
    if type(maximum) is not int or maximum < 0:
        raise ValueError("The turn play limit must be a nonnegative whole number.")


def normalize_individual_play_limits(enabled, limits, player_count):
    if type(enabled) is not bool:
        raise ValueError("enable_individual_play_limits must be true or false")
    if (not isinstance(limits, list)
            or any(limit is not None and (type(limit) is not int or limit < 0) for limit in limits)):
        raise ValueError("Individual play limits must be nonnegative whole numbers or null for the common limit.")
    if enabled and len(limits) != player_count:
        raise ValueError("Choose one play limit or common-limit entry per player.")
    return list(limits)


def effective_turn_play_limit(game, player=None):
    if not game.enable_turn_play_limit:
        return None
    player = game.current_player_index if player is None else player
    if type(player) is not int or not 0 <= player < len(game.players):
        raise ValueError("Choose an existing player for the play limit.")
    if game.enable_individual_play_limits:
        override = game.individual_play_limits[player]
        if override is not None:
            return override
    return game.turn_play_limit


def remaining_turn_plays(game):
    if not game.enable_turn_play_limit:
        return None
    return max(0, effective_turn_play_limit(game) - game.cards_played_this_turn)


def validate_draw_before_play(enabled):
    if type(enabled) is not bool:
        raise ValueError("require_draw_minimum_before_play must be true or false")


def require_turn_plays(game, count=1):
    if game.require_draw_minimum_before_play or game.block_draw_after_play:
        from .turndrawminimum import missing_turn_draws, draw_minimum_waived
        missing = missing_turn_draws(game)
        if missing and not draw_minimum_waived(game):
            raise ActionValidationError("draw_before_play_required",
                f"Draw at least {missing} more cards to meet your turn draw minimum before playing.")
    remaining = remaining_turn_plays(game)
    if remaining is not None and count > remaining:
        raise ActionValidationError("play_limit_exceeded",
            f"The turn play limit is {effective_turn_play_limit(game)}; {game.cards_played_this_turn} cards "
            f"have already been played. Only {remaining} plays remain this turn.")
