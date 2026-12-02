"""Atomic distribution to a common target, allowing unequal starting hands."""
from .actionerrors import ActionValidationError
from .actionavailability import ActionContext, action_availability
from .drawpiles import resolve_draw_pile


def deal_target_bounds(game, draw_pile_id="main"):
    """Return meaningful target bounds using only current source cards and active seats."""
    pile = resolve_draw_pile(game, draw_pile_id)
    counts = [len(game.players[i].hand) for i in game.active_player_indices()]
    if not counts:
        return 0, 0
    low = min(counts)
    high = low + len(pile.cards)
    while low < high:
        middle = (low + high + 1) // 2
        if sum(max(0, middle - count) for count in counts) <= len(pile.cards):
            low = middle
        else:
            high = middle - 1
    return min(counts) + 1, low


def deal_to_hand_size(game, target_size, draw_pile_id="main", player_targets=None):
    available = action_availability(game, "deal_to_hand_size", ActionContext(draw_pile_id=draw_pile_id))
    if not available.allowed:
        raise ActionValidationError(available.code, available.reason)
    if type(target_size) is not int or target_size < 0:
        raise ActionValidationError("invalid_count", "Choose a nonnegative whole-number target hand size.")
    if player_targets is not None:
        if not game.allow_individual_deal_targets:
            raise ActionValidationError("action_disabled", "Individual deal targets are disabled.")
        if (not isinstance(player_targets, list) or len(player_targets) != len(game.players)
                or any(value is not None and (type(value) is not int or value < 0) for value in player_targets)):
            raise ActionValidationError("invalid_count", "Choose one nonnegative target or null for each player.")
    targets = [target_size if player_targets is None or value is None else value
               for value in (player_targets if player_targets is not None else [None] * len(game.players))]
    pile = resolve_draw_pile(game, draw_pile_id)
    players = game.active_player_indices()
    if game.turn_direction == -1:
        players = list(reversed(players))
    start = players.index(game.current_player_index)
    players = players[start:] + players[:start]
    needs = {i: max(0, targets[i] - len(game.players[i].hand)) for i in players}
    total = sum(needs.values())
    if not total:
        raise ActionValidationError("hand_target_reached", "All active players already have at least the target number of cards.")
    if total > len(pile.cards):
        raise ActionValidationError("insufficient_cards", "The selected draw pile has too few cards for the entire distribution.")
    remaining = dict(needs)
    while any(remaining.values()):
        for player in players:
            if not remaining[player]:
                continue
            card = (game.deck if draw_pile_id == "main" else pile).draw_card()
            if card is None:
                raise ActionValidationError("action_rejected", "The cards could not be dealt.")
            game.players[player].draw_card(card)
            remaining[player] -= 1
    details = ({"player_targets": tuple((game.players[i].name, targets[i]) for i in players)}
               if player_targets is not None else {})
    game.log_action(game.players[game.current_player_index].name, "deal_to_hand_size", target_size=target_size,
                    count=total, recipients=tuple((game.players[i].name, needs[i]) for i in players if needs[i]),
                    draw_pile_id=draw_pile_id, **details)
    return total
