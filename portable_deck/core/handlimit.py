"""Optional hand-size restriction at turn end; card-gaining actions remain legal."""
from .actionerrors import ActionValidationError


def validate_end_turn_hand_limit(enabled, limit):
    if type(enabled) is not bool:
        raise ValueError("enable_end_turn_hand_limit must be true or false")
    if type(limit) is not int or limit < 0:
        raise ValueError("The end-turn hand limit must be a nonnegative whole number.")


def hand_limit_excess(game):
    if not game.enable_end_turn_hand_limit or game.current_player_index not in game.active_player_indices():
        return 0
    return max(0, len(game.players[game.current_player_index].hand) - game.end_turn_hand_limit)


def end_turn_hand_limit_error(game):
    excess = hand_limit_excess(game)
    if excess:
        count = len(game.players[game.current_player_index].hand)
        return ActionValidationError("hand_limit_exceeded",
            f"Your hand has {count} cards; the end-turn limit is {game.end_turn_hand_limit}. "
            f"Reduce your hand by at least {excess} before ending the turn.")
    return None
