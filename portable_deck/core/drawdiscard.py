"""Atomic top-first draw-pile transfer to a chosen public discard destination."""
from .actionerrors import ActionValidationError
from .actionavailability import ActionContext, action_availability
from .discardvalidation import discard_destination
from .drawpiles import resolve_draw_pile


def discard_draw_cards(game, count, pile_index=0, personal=False, draw_pile_id="main"):
    available = action_availability(game, "discard_draw_cards", ActionContext(draw_pile_id=draw_pile_id))
    if not available.allowed:
        raise ActionValidationError(available.code, available.reason)
    if type(count) is not int or count < 1:
        raise ActionValidationError("invalid_count", "Choose a positive whole number of cards to discard.")
    destination = discard_destination(game, pile_index, personal)
    if destination is None:
        raise ActionValidationError("invalid_pile", "Choose an available discard destination.")
    pile = resolve_draw_pile(game, draw_pile_id)
    if count > len(pile.cards):
        raise ActionValidationError("insufficient_cards", "The source has too few cards for the entire discard.")
    player = game.players[game.current_player_index].name
    name = f"{player}'s discard {pile_index + 1}" if personal else f"Shared discard {pile_index + 1}"
    for _ in range(count):
        card = (game.deck if draw_pile_id == "main" else pile).draw_card()
        if card is None:
            raise ActionValidationError("action_rejected", "The cards could not be discarded.")
        destination.append(card)
        game.log_action(player, "discard_draw_card", card, draw_pile_id=draw_pile_id, destination=name)
    return count
