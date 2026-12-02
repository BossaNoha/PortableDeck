"""Atomic table-to-draw return with no disclosure of face-down identities."""
from .actionerrors import ActionValidationError
from .actionavailability import ActionContext, action_availability
from .drawpiles import resolve_draw_pile
from .selectionsnapshot import build_selection_snapshot


def return_table_cards(game, indices, destination_end="top", draw_pile_id="main", expected_table_revision=None):
    available = action_availability(game, "return_table_cards", ActionContext(draw_pile_id=draw_pile_id))
    if not available.allowed:
        raise ActionValidationError(available.code, available.reason)
    if expected_table_revision is not None and expected_table_revision != build_selection_snapshot(game).table_revision:
        raise ActionValidationError("stale_table", "The table changed. Reopen the card selector.")
    if (not isinstance(indices, (list, tuple)) or not indices
            or any(type(index) is not int or not 0 <= index < len(game.table_cards) for index in indices)
            or len(set(indices)) != len(indices)):
        raise ActionValidationError("invalid_selection", "Choose at least one distinct available table card.")
    if destination_end not in ("top", "bottom"):
        raise ActionValidationError("invalid_target", "Choose top or bottom for the destination.")
    target = resolve_draw_pile(game, draw_pile_id)
    indices = sorted(indices)
    cards = [game.table_cards[index]["card"] for index in indices]
    for index in reversed(indices):
        game.table_cards.pop(index)
    if game.allow_positioned_play or game.allow_move_cards_on_table or game.allow_play_in_front_of_players:
        game._compact_main_line()
    if destination_end == "top":
        target.cards[0:0] = cards
    else:
        target.cards.extend(cards)
    game.log_action(game.players[game.current_player_index].name, "return_table_cards", count=len(cards),
                    draw_pile_id=draw_pile_id, destination_end=destination_end)
    return len(cards)
