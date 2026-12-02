"""Private searches of accessible remaining draw cards, without client dependencies."""
from dataclasses import dataclass
from uuid import uuid4

from .actionavailability import ActionContext, action_availability
from .actionerrors import ActionValidationError


@dataclass(frozen=True)
class DrawSearchView:
    viewer: int
    draw_pile_id: str
    pile_name: str
    cards: tuple[str, ...]
    token: str


def search_draw_pile(game, query="", draw_pile_id="main"):
    available = action_availability(game, "search_draw_pile", ActionContext(draw_pile_id=draw_pile_id))
    if not available.allowed:
        raise ActionValidationError(available.code, available.reason)
    return _search_after_validation(game, query, draw_pile_id)


def _search_after_validation(game, query, draw_pile_id):
    if not isinstance(query, str):
        raise ActionValidationError("invalid_query", "Use text to search card names.")
    pile = game.draw_piles.get(draw_pile_id)
    original = tuple(pile.cards)
    query = query.strip().casefold()
    matches = tuple(i for i, card in enumerate(original) if query in card.casefold())
    name = next(p.name for p in game.draw_piles.view() if p.id == draw_pile_id)
    token = uuid4().hex
    # One transient capability. Searches and their contents never enter saves or public views.
    game._draw_search_tickets = {token: (game.current_player_index, draw_pile_id,
                                       original, matches, len(game.history))}
    return DrawSearchView(game.current_player_index, draw_pile_id, name,
                          tuple(original[i] for i in matches), token)


def take_searched_card(game, token, index, draw_pile_id="main"):
    available = action_availability(game, "take_searched_card", ActionContext(draw_pile_id=draw_pile_id))
    if not available.allowed:
        raise ActionValidationError(available.code, available.reason)
    return _take_after_validation(game, token, index, draw_pile_id)


def _take_after_validation(game, token, index, draw_pile_id):
    ticket = getattr(game, "_draw_search_tickets", {}).get(token) if isinstance(token, str) else None
    if ticket is None:
        raise ActionValidationError("stale_preview", "Open a fresh private search before choosing a card.")
    viewer, source, original, matches, history_size = ticket
    pile = game.draw_piles.get(draw_pile_id)
    if (viewer != game.current_player_index or source != draw_pile_id
            or tuple(pile.cards) != original or len(game.history) != history_size):
        raise ActionValidationError("stale_preview", "The draw pile or turn changed. Open a fresh search.")
    if type(index) is not int or not 0 <= index < len(matches):
        raise ActionValidationError("invalid_selection", "Choose a card from the private search results.")
    from .turndrawlimit import turn_draw_limit_error
    error = turn_draw_limit_error(game)
    if error:
        raise error
    card = pile.cards.pop(matches[index])
    player = game.players[viewer]
    player.draw_card(card)
    game.cards_drawn_this_turn += 1
    game.log_action(player.name, "draw_card_searched", draw_pile_id=draw_pile_id)
    return card
