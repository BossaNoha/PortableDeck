"""Draw one bottom card using the same budget and linked-refill semantics as top draws."""
from .drawpiles import resolve_draw_pile
from .turndrawlimit import turn_draw_limit_error
from .drawrecycling import draw_capacity


def _draw_bottom_card(game, draw_pile_id):
    pile = resolve_draw_pile(game, draw_pile_id)
    error = turn_draw_limit_error(game)
    if error:
        raise error
    if not pile.cards and draw_capacity(game, draw_pile_id):
        game.recycle_discard_into_deck(draw_pile_id)
    if not pile.cards:
        return None
    card = pile.cards.pop()
    player = game.players[game.current_player_index]
    player.draw_card(card)
    game.cards_drawn_this_turn += 1
    game.log_action(player.name, "draw_card_from_bottom", draw_pile_id=draw_pile_id)
    return card
