"""Reapply the initial card setup while keeping the current match and its history."""
import copy
import random

from .gamecreation import configured_game_parameters, create_configured_game


def _starting_player(game):
    active = game.active_player_indices()
    if game.rotate_starting_player_on_restart:
        candidate = (game.round_start_player_index + 1) % len(game.players)
    elif game.starting_player_mode == "random":
        return random.choice(active)
    else:
        candidate = game.starting_player_index if game.starting_player_mode == "chosen" else 0
    return next((candidate + offset) % len(game.players) for offset in range(len(game.players))
                if (candidate + offset) % len(game.players) in active)


def _new_deal_after_validation(game):
    # Prepare the complete deal independently. Validation never partially clears a live table.
    fresh = create_configured_game(configured_game_parameters(game))
    fresh.left_players = list(game.left_players)
    from .initialhands import initial_hand_sizes
    fresh.initial_hand_counts = initial_hand_sizes(game, game.cards_per_player)
    for player in game.left_players:
        fresh.initial_hand_counts[player] = 0
    fresh.enable_individual_initial_hands = True
    fresh.start(game.cards_per_player, starting_player_override=_starting_player(game))
    # Retain runtime pile metadata using the same policy as restart. Configured piles refill.
    piles = fresh.draw_piles.snapshot()
    known = {pile["id"] for pile in piles}
    for pile in game.draw_piles.snapshot():
        if pile["id"] == "main":
            piles[0] = pile
        elif pile["id"] not in known:
            piles.append({**pile, "cards": []})
    fresh.draw_piles.restore(piles)
    game.log_draws_for_turn()
    state = game.capture_undo_state()
    dealt = fresh.capture_undo_state()
    for field in ("players", "remaining_deck", "draw_piles", "personal_piles", "card_states", "reaction_turn", "reaction_queue", "group_round", "secret_archive", "secret_role_assignments", "table_cards",
                  "discard_pile", "discard_piles", "personal_discard_piles", "current_player_index",
                  "round_start_player_index", "cards_drawn_this_turn", "discard_draws_this_turn", "cards_played_this_turn"):
        state[field] = copy.deepcopy(dealt[field])
    game.session.restore(state)
    from .selectionsnapshot import invalidate_hand_snapshot
    for owner in range(len(game.players)):
        invalidate_hand_snapshot(game, owner)
    markers = getattr(game, "_selection_markers", None)
    if markers is not None:
        markers.table = None
    game.log_action(game.players[game.current_player_index].name, "new_deal_started")
    return True
