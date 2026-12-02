"""Public top-card placement without passing through a private hand."""
import copy

from .actionerrors import ActionValidationError
from .actionavailability import ActionContext, action_availability
from .drawpiles import resolve_draw_pile


def reveal_table_position(game, position=None):
    if position is None:
        position = game.default_table_position()
        if position is None or tuple(position) not in game.available_table_positions():
            raise ActionValidationError("table_full", "The table has no available default position.")
    if (not isinstance(position, (list, tuple)) or len(position) != 2
            or any(type(value) is not int for value in position)
            or tuple(position) not in game.available_table_positions()):
        raise ActionValidationError("invalid_target", "Choose an available empty table position.")
    return list(position)


def reveal_to_table(game, draw_pile_id="main", position=None):
    available = action_availability(game, "reveal_to_table", ActionContext(draw_pile_id=draw_pile_id,
                                                                          target_position=position))
    if not available.allowed:
        raise ActionValidationError(available.code, available.reason)
    position = reveal_table_position(game, position)
    return _place_top_card(game, draw_pile_id, position)


def _place_top_card(game, draw_pile_id, position, face_up=True):
    pile = resolve_draw_pile(game, draw_pile_id)
    card = (game.deck if draw_pile_id == "main" else pile).draw_card()
    if card is None:
        raise ActionValidationError("empty_deck", "The selected draw pile is empty.")
    player = game.players[game.current_player_index].name
    game.table_cards.append(dict(player=player, card=card, face_up=face_up, position=position))
    if face_up:
        game.log_action(player, "reveal_to_table", card, draw_pile_id=draw_pile_id, position=position)
        return card
    game.log_action(player, "place_draw_face_down", draw_pile_id=draw_pile_id, position=position, face_up=False)
    return None


def _position_planner(game):
    planner = copy.copy(game)
    planner.table_cards = copy.deepcopy(game.table_cards)
    return planner


def reveal_capacity(game, draw_pile_id="main"):
    """Count default placements without drawing or changing the real table."""
    planner = _position_planner(game)
    count = 0
    for _ in resolve_draw_pile(game, draw_pile_id).cards:
        try:
            position = reveal_table_position(planner)
        except ActionValidationError:
            break
        planner.table_cards.append({"position": position})
        count += 1
    return count


def reveal_many_to_table(game, count, draw_pile_id="main"):
    available = action_availability(game, "reveal_many_to_table", ActionContext(draw_pile_id=draw_pile_id))
    if not available.allowed:
        raise ActionValidationError(available.code, available.reason)
    positions = _plan_positions(game, count, draw_pile_id)
    return tuple(_place_top_card(game, draw_pile_id, position) for position in positions)


def _plan_positions(game, count, draw_pile_id):
    if type(count) is not int or count < 1:
        raise ActionValidationError("invalid_count", "Choose a positive whole number of cards to place.")
    if count > len(resolve_draw_pile(game, draw_pile_id).cards):
        raise ActionValidationError("insufficient_cards", "The selected source has too few cards for the entire placement.")
    planner = _position_planner(game)
    positions = []
    for _ in range(count):
        position = reveal_table_position(planner)
        planner.table_cards.append({"position": position})
        positions.append(position)
    return positions


def place_draw_face_down(game, count=1, draw_pile_id="main"):
    available = action_availability(game, "place_draw_face_down", ActionContext(draw_pile_id=draw_pile_id))
    if not available.allowed:
        raise ActionValidationError(available.code, available.reason)
    positions = _plan_positions(game, count, draw_pile_id)
    for position in positions:
        _place_top_card(game, draw_pile_id, position, face_up=False)
    return len(positions)
