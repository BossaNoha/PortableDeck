"""Private, order-preserving transfers between accessible draw piles."""
from .actionerrors import ActionValidationError
from .actionavailability import ActionContext, action_availability
from .drawpiles import draw_pile_options, resolve_draw_pile


def draw_transfer_targets(game, source_id="main"):
    resolve_draw_pile(game, source_id)
    return tuple(pile for pile in draw_pile_options(game) if pile.id != source_id)


def transfer_draw_cards(game, count, target_pile_id, destination_end="top", draw_pile_id="main"):
    available = action_availability(game, "transfer_draw_cards", ActionContext(draw_pile_id=draw_pile_id))
    if not available.allowed:
        raise ActionValidationError(available.code, available.reason)
    if type(count) is not int or count < 1:
        raise ActionValidationError("invalid_count", "Choose a positive whole number of cards to transfer.")
    if destination_end not in ("top", "bottom"):
        raise ActionValidationError("invalid_target", "Choose top or bottom for the destination.")
    source = resolve_draw_pile(game, draw_pile_id)
    target = resolve_draw_pile(game, target_pile_id)
    if target_pile_id == draw_pile_id:
        raise ActionValidationError("invalid_target", "Choose a different destination draw pile.")
    if count > len(source.cards):
        raise ActionValidationError("insufficient_cards", "The source has too few cards for the entire transfer.")
    cards = source.cards[:count]
    del source.cards[:count]
    if destination_end == "top":
        target.cards[0:0] = cards
    else:
        target.cards.extend(cards)
    game.log_action(game.players[game.current_player_index].name, "transfer_draw_cards", count=count,
                    source_id=draw_pile_id, target_id=target_pile_id, destination_end=destination_end)
    return count
