"""Private, immutable look at remaining draw cards; never changes game state."""
from dataclasses import dataclass
from .actionavailability import ActionContext, action_availability
from .actionerrors import ActionValidationError


@dataclass(frozen=True)
class DrawPeekView:
    viewer: int
    draw_pile_id: str
    pile_name: str
    cards: tuple[str, ...]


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
    return DrawPeekView(game.current_player_index, draw_pile_id, name, tuple(pile.cards[:count]))
