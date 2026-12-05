"""Atomic direct distribution from a draw pile into an accessible personal pile."""
from .actionerrors import ActionValidationError
from .actionavailability import ActionContext, action_availability
from .drawpiles import resolve_draw_pile
from .piletransfer import accessible_pile_options


def draw_personal_targets(game):
    return tuple(pile for pile in accessible_pile_options(game) if pile.owner not in game.left_players)


def deal_draw_to_personal_pile(game, count, owner, pile_index, draw_pile_id="main"):
    available = action_availability(game, "deal_draw_to_personal_pile", ActionContext(draw_pile_id=draw_pile_id))
    if not available.allowed:
        raise ActionValidationError(available.code, available.reason)
    if type(count) is not int or count < 1:
        raise ActionValidationError("invalid_count", "Choose a positive whole number of cards.")
    if (type(owner) is not int or type(pile_index) is not int or not 0 <= owner < len(game.players)
            or not 0 <= pile_index < len(game.personal_piles[owner])):
        raise ActionValidationError("invalid_pile", "Choose an existing personal pile.")
    if owner in game.left_players:
        raise ActionValidationError("target_left", "Choose a pile owned by an active player.")
    if not game.can_access_personal_pile(owner, pile_index):
        raise ActionValidationError("access_denied", "You do not have access to this personal pile.")
    pile = resolve_draw_pile(game, draw_pile_id)
    if count > len(pile.cards):
        raise ActionValidationError("insufficient_cards", "The source has too few cards for the entire distribution.")
    size = len(game.personal_piles[owner][pile_index])
    game.require_personal_slot_access(owner, pile_index, range(size, size + count))
    player = game.players[game.current_player_index].name
    for _ in range(count):
        card = (game.deck if draw_pile_id == "main" else pile).draw_card()
        if card is None:
            raise ActionValidationError("action_rejected", "The cards could not be dealt.")
        game._insert_personal_pile_card(owner, pile_index, card)
        game.log_action(player, "deal_draw_to_personal_pile", game.public_personal_card(owner, pile_index, card), draw_pile_id=draw_pile_id,
                        owner=game.players[owner].name, pile=pile_index + 1)
    return count
