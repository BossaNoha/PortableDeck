"""Private draw-pile previews and validated top-card reordering."""
from dataclasses import dataclass
from uuid import uuid4
from .actionavailability import ActionContext, action_availability
from .actionerrors import ActionValidationError


@dataclass(frozen=True)
class DrawPeekView:
    viewer: int
    draw_pile_id: str
    pile_name: str
    cards: tuple[str, ...]
    token: str = ""


def peek_draw_pile(game, count, draw_pile_id="main"):
    available = action_availability(game, "peek_draw_pile", ActionContext(draw_pile_id=draw_pile_id))
    if not available.allowed:
        raise ActionValidationError(available.code, available.reason)
    return _peek_after_validation(game, count, draw_pile_id)


def _peek_after_validation(game, count, draw_pile_id):
    """Build the private result after the controller/query checked availability."""
    if type(count) is not int or count < 1:
        raise ActionValidationError("invalid_count", "Choose a positive whole number of cards to peek at.")
    pile = game.draw_piles.get(draw_pile_id)
    if count > len(pile.cards):
        raise ActionValidationError("insufficient_cards", "The draw pile has too few remaining cards for this peek.")
    name = next(pile.name for pile in game.draw_piles.view() if pile.id == draw_pile_id)
    token = ""
    getattr(game, "_draw_peek_tickets", {}).clear()
    if game.allow_reorder_draw_peek or game.allow_bottom_draw_peek:
        token = uuid4().hex
        # A single transient capability, never serialized or exposed in public views.
        game._draw_peek_tickets = {token: (game.current_player_index, draw_pile_id,
                                          tuple(pile.cards), count, len(game.history))}
    return DrawPeekView(game.current_player_index, draw_pile_id, name, tuple(pile.cards[:count]), token)


def reorder_draw_peek(game, token, order, draw_pile_id="main"):
    available = action_availability(game, "reorder_draw_peek", ActionContext(draw_pile_id=draw_pile_id))
    if not available.allowed:
        raise ActionValidationError(available.code, available.reason)
    return _reorder_after_validation(game, token, order, draw_pile_id)


def bottom_draw_peek(game, token, order=None, draw_pile_id="main"):
    available = action_availability(game, "bottom_draw_peek", ActionContext(draw_pile_id=draw_pile_id))
    if not available.allowed:
        raise ActionValidationError(available.code, available.reason)
    return _reorder_after_validation(game, token, order, draw_pile_id, destination="bottom")


def _reorder_after_validation(game, token, order, draw_pile_id, destination="top"):
    tickets = getattr(game, "_draw_peek_tickets", {})
    ticket = tickets.get(token) if isinstance(token, str) else None
    if ticket is None:
        raise ActionValidationError("stale_preview", "Open a fresh private preview before changing draw cards.")
    viewer, source, original, count, history_size = ticket
    pile = game.draw_piles.get(draw_pile_id)
    if (viewer != game.current_player_index or source != draw_pile_id
            or tuple(pile.cards) != original or len(game.history) != history_size):
        raise ActionValidationError("stale_preview", "The draw pile or turn changed. Open a fresh preview.")
    if order is None and destination == "bottom":
        order = list(range(count))
    if (not isinstance(order, (list, tuple)) or len(order) != count
            or any(type(index) is not int for index in order) or set(order) != set(range(count))):
        raise ActionValidationError("invalid_order", "Use every preview position exactly once.")
    changed_order = list(order) != list(range(count))
    if changed_order and not game.allow_reorder_draw_peek:
        raise ActionValidationError("action_disabled", "Reordering privately peeked cards is disabled.")
    if not changed_order and (destination == "top" or count == len(original)):
        raise ActionValidationError("same_order", "This would leave the draw pile unchanged.")
    moved = [original[index] for index in order]
    if destination == "bottom":
        pile.cards[:] = list(original[count:]) + moved
    else:
        pile.cards[:count] = moved
    game.log_action(game.players[viewer].name, "draw_cards_bottomed" if destination == "bottom" else "draw_cards_reordered",
                    count=count, draw_pile_id=draw_pile_id)
    return count
