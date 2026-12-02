"""Non-top draws sharing normal budgets, refilling and private event semantics."""
import random
from .drawpiles import resolve_draw_pile
from .turndrawlimit import turn_draw_limit_error
from .drawrecycling import draw_capacity


def _draw_bottom_card(game, draw_pile_id):
    return _draw_variant_card(game, draw_pile_id, random_pick=False)


def _draw_random_card(game, draw_pile_id):
    return _draw_variant_card(game, draw_pile_id, random_pick=True)


def _draw_variant_card(game, draw_pile_id, random_pick):
    pile = resolve_draw_pile(game, draw_pile_id)
    error = turn_draw_limit_error(game)
    if error:
        raise error
    if not pile.cards and draw_capacity(game, draw_pile_id):
        game.recycle_discard_into_deck(draw_pile_id)
    if not pile.cards:
        return None
    index = random.randrange(len(pile.cards)) if random_pick else -1
    card = pile.cards.pop(index)
    player = game.players[game.current_player_index]
    player.draw_card(card)
    game.cards_drawn_this_turn += 1
    game.log_action(player.name, "draw_card_random" if random_pick else "draw_card_from_bottom", draw_pile_id=draw_pile_id)
    return card
