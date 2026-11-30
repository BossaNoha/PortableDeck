"""Move cards within the current hand while preserving revealed-card identity."""
from .actionavailability import ActionContext, action_availability
from .actionerrors import ActionValidationError
from .selectionsnapshot import invalidate_hand_snapshot


def move_hand_card(game, source, target):
    available = action_availability(game, "move_hand_card", ActionContext(hand_index=source))
    if not available.allowed:
        raise ActionValidationError(available.code, available.reason)
    player = game.players[game.current_player_index]
    if type(target) is not int or not 0 <= target < len(player.hand):
        raise ActionValidationError("invalid_position", "Choose an existing position in your hand.")
    if source == target:
        raise ActionValidationError("same_position", "Choose a different hand position.")
    order = list(range(len(player.hand)))
    order.insert(target, order.pop(source))
    cards, revealed = list(player.hand), set(player.revealed_indices)
    player.hand[:] = [cards[index] for index in order]
    player.revealed_indices = {index for index, previous in enumerate(order) if previous in revealed}
    invalidate_hand_snapshot(game, game.current_player_index)
    game.log_action(player.name, "hand_reordered")
    return target
