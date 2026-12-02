"""Optional shared per-turn budget for cards played from the current hand."""
from .actionerrors import ActionValidationError

PLAY_ACTIONS = frozenset({"play_card", "play_cards", "play_at_position", "play_face_down",
                          "play_personal_pile", "swap_table_card"})


def validate_turn_play_limit(enabled, maximum):
    if type(enabled) is not bool:
        raise ValueError("enable_turn_play_limit must be true or false")
    if type(maximum) is not int or maximum < 0:
        raise ValueError("The turn play limit must be a nonnegative whole number.")


def remaining_turn_plays(game):
    if not game.enable_turn_play_limit:
        return None
    return max(0, game.turn_play_limit - game.cards_played_this_turn)


def require_turn_plays(game, count=1):
    remaining = remaining_turn_plays(game)
    if remaining is not None and count > remaining:
        raise ActionValidationError("play_limit_exceeded",
            f"The turn play limit is {game.turn_play_limit}; {game.cards_played_this_turn} cards "
            f"have already been played. Only {remaining} plays remain this turn.")
