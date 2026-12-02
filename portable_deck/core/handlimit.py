"""Optional hand-size restriction at turn end; card-gaining actions remain legal."""
from .actionerrors import ActionValidationError


def validate_end_turn_hand_limit(enabled, limit):
    if type(enabled) is not bool:
        raise ValueError("enable_end_turn_hand_limit must be true or false")
    if type(limit) is not int or limit < 0:
        raise ValueError("The end-turn hand limit must be a nonnegative whole number.")


def normalize_individual_hand_limits(enabled, limits, player_count):
    if type(enabled) is not bool:
        raise ValueError("enable_individual_hand_limits must be true or false")
    if (not isinstance(limits, list)
            or any(limit is not None and (type(limit) is not int or limit < 0) for limit in limits)):
        raise ValueError("Individual hand limits must be nonnegative whole numbers or null for the common limit.")
    if enabled and len(limits) != player_count:
        raise ValueError("Choose one hand limit or common-limit entry per player.")
    return list(limits)


def effective_end_turn_hand_limit(game, player=None):
    if not game.enable_end_turn_hand_limit:
        return None
    player = game.current_player_index if player is None else player
    if type(player) is not int or not 0 <= player < len(game.players):
        raise ValueError("Choose an existing player for the hand limit.")
    if game.enable_individual_hand_limits:
        override = game.individual_hand_limits[player]
        if override is not None:
            return override
    return game.end_turn_hand_limit


def hand_limit_excess(game):
    if not game.enable_end_turn_hand_limit or game.current_player_index not in game.active_player_indices():
        return 0
    return max(0, len(game.players[game.current_player_index].hand) - effective_end_turn_hand_limit(game))


def end_turn_hand_limit_error(game):
    excess = hand_limit_excess(game)
    if excess:
        count = len(game.players[game.current_player_index].hand)
        return ActionValidationError("hand_limit_exceeded",
            f"Your hand has {count} cards; the end-turn limit is {effective_end_turn_hand_limit(game)}. "
            f"Reduce your hand by at least {excess} before ending the turn.")
    return None
