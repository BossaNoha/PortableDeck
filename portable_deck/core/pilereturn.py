"""Return selected accessible personal-pile cards to a draw pile in top-first order."""
from .actionerrors import ActionValidationError
from .actionavailability import ActionContext, action_availability
from .drawpiles import resolve_draw_pile
from .piletransfer import _accessible_source, _selected_personal_indices


def return_personal_cards(game, owner, pile_index, indices, destination_end="top", draw_pile_id="main", expected_source=None):
    available = action_availability(game, "return_personal_cards", ActionContext(draw_pile_id=draw_pile_id))
    if not available.allowed:
        raise ActionValidationError(available.code, available.reason)
    source = _accessible_source(game, owner, pile_index)
    indices = _selected_personal_indices(game, owner, pile_index, indices, expected_source)
    if destination_end not in ("top", "bottom"):
        raise ActionValidationError("invalid_target", "Choose top or bottom for the destination.")
    target = resolve_draw_pile(game, draw_pile_id)
    cards = [source[index] for index in reversed(indices)]
    for index in reversed(indices):
        source.pop(index)
    if destination_end == "top":
        target.cards[0:0] = cards
    else:
        target.cards.extend(cards)
    game.log_action(game.players[game.current_player_index].name, "return_personal_cards", count=len(cards),
                    source=game.players[owner].name, source_pile=pile_index + 1,
                    draw_pile_id=draw_pile_id, destination_end=destination_end)
    return len(cards)
