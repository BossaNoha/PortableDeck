"""Starting seat selection and round boundaries, without interface dependencies."""
import random


def validate_starting_player(mode, index, player_count):
    if not isinstance(mode, str) or mode not in {"first", "chosen", "random"}:
        raise ValueError("Starting player mode must be first, chosen or random.")
    if type(index) is not int or not 0 <= index < player_count:
        raise ValueError("Choose an existing starting player.")


def validate_starter_rotation(enabled):
    if type(enabled) is not bool:
        raise ValueError("rotate_starting_player_on_restart must be true or false")


def restart_starting_player(game):
    validate_starter_rotation(game.rotate_starting_player_on_restart)
    return ((game.round_start_player_index + 1) % len(game.players)
            if game.rotate_starting_player_on_restart else None)


def select_starting_player(game, override=None):
    validate_starting_player(game.starting_player_mode, game.starting_player_index, len(game.players))
    if override is not None:
        validate_starting_player("chosen", override, len(game.players))
        return override
    if game.starting_player_mode == "random":
        return random.choice(range(len(game.players)))
    return game.starting_player_index if game.starting_player_mode == "chosen" else 0


def crosses_round_boundary(game, current, following):
    size = len(game.players)
    current = (current - game.round_start_player_index) % size
    following = (following - game.round_start_player_index) % size
    return following <= current if game.turn_direction == 1 else following >= current
