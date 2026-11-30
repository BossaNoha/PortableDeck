"""Shared chip parameter validation for model and session callers."""
from .actionerrors import ActionValidationError as Error


def chip_action_error(game, action, player_index=None, amount=None, payouts=None):
    if not game.enable_chip_accounts:
        return Error("action_disabled", "Chip accounts are disabled.")
    if action == "split_pot" and not game.allow_split_pot:
        return Error("action_disabled", "Splitting the pot is disabled.")
    if action == "take_partial_pot" and not game.allow_partial_pot_withdrawal:
        return Error("action_disabled", "Partial pot withdrawals are disabled.")
    if action in {"buy_chips", "take_pot", "take_partial_pot"}:
        if (not isinstance(player_index, int) or isinstance(player_index, bool)
                or not 0 <= player_index < len(game.players)):
            return Error("invalid_target", "Choose a valid player to receive the pot." if action in {"take_pot", "take_partial_pot"}
                         else "Choose a valid player to receive chips.")
    if action == "play_chips":
        if game.pending_pot_withdrawal is not None:
            return Error("pot_approval_pending", "Chip play is paused while the pot withdrawal is awaiting approval.")
        if not isinstance(amount, int) or isinstance(amount, bool):
            return Error("invalid_amount", f"The minimum bet is {game.minimum_bet} chips.")
        if amount < game.minimum_bet:
            return Error("minimum_bet_not_met", f"The minimum bet is {game.minimum_bet} chips.")
        if amount > game.chip_balance(game.current_player_index):
            return Error("insufficient_chips", f"{game.players[game.current_player_index].name} does not have enough chips.")
    elif action == "buy_chips":
        if not isinstance(amount, int) or isinstance(amount, bool) or amount < 1:
            return Error("invalid_amount", "Enter a positive whole number of chips.")
    elif action in {"take_pot", "take_partial_pot", "split_pot"}:
        if game.chip_pot < 1:
            return Error("empty_pot", "There are no chips in the pot.")
        if game.pending_pot_withdrawal is not None:
            return Error("pot_approval_pending", "A pot withdrawal request is already waiting for approval.")
        if action == "split_pot":
            return pot_split_error(game, payouts)
        if action == "take_partial_pot":
            return pot_amount_error(game, amount)
    else:
        raise ValueError(f"Unknown chip action: {action}")
    return None


def pot_amount_error(game, amount):
    """Validate an explicit payout, including when final approval is applied."""
    if type(amount) is not int or amount < 1:
        return Error("invalid_amount", "Enter a positive whole number of chips to pay from the pot.")
    if amount > game.chip_pot:
        return Error("insufficient_pot", f"The pot contains only {game.chip_pot} chips.")
    return None


def pot_split_error(game, payouts):
    """Validate a complete explicit distribution before any accounts change."""
    if not isinstance(payouts, (list, tuple)) or len(payouts) < 2:
        return Error("invalid_payouts", "Choose at least two different players and their amounts.")
    seen = set()
    total = 0
    for payout in payouts:
        if not isinstance(payout, (list, tuple)) or len(payout) != 2:
            return Error("invalid_payouts", "Each payout must contain a player and an amount.")
        player, amount = payout
        if type(player) is not int or not 0 <= player < len(game.players) or player in seen:
            return Error("invalid_target", "Choose different valid players for the split.")
        seen.add(player)
        error = pot_amount_error(game, amount)
        if error:
            return error
        total += amount
    return pot_amount_error(game, total)
