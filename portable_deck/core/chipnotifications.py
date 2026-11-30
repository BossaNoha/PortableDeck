"""Read-only chip approval prompts for any client."""
from dataclasses import dataclass


@dataclass(frozen=True)
class PotConfirmationNotification:
    kind: str
    recipient: int
    requester: int
    beneficiary: int | None
    amount: int
    title: str
    message: str
    payouts: tuple[tuple[int, int], ...] = ()


def pot_confirmation_notification(game):
    """Prepare a prompt for the current eligible voter without changing state."""
    g = game
    if (not g.enable_chip_accounts or g.current_player_index not in g.active_player_indices()
            or not g.current_player_must_confirm_pot_withdrawal()):
        return None
    request = g.pending_pot_withdrawal
    if "payouts" in request:
        payouts = tuple(tuple(p) for p in request["payouts"])
        distribution = "\n".join(f"{g.players[i].name}: {n} chips" for i, n in payouts)
        total = sum(n for _, n in payouts)
        return PotConfirmationNotification(
            "pot_approval", g.current_player_index, request["requester"], None, total,
            "Confirm pot split",
            f"{g.players[request['requester']].name} requested this distribution:\n{distribution}"
            f"\nTotal: {total}; remaining pot: {g.chip_pot - total}.\n\nDo you approve?", payouts)
    requester, beneficiary = request["requester"], request["recipient"]
    voter = g.current_player_index
    amount = request.get("amount", g.chip_pot)
    what = f"{amount} chips from the pot" if "amount" in request else f"the {g.chip_pot}-chip pot"
    return PotConfirmationNotification(
        "pot_approval", voter, requester, beneficiary, amount,
        "Confirm pot withdrawal",
        f"{g.players[requester].name} requested to give {what} "
        f"to {g.players[beneficiary].name}.\n\nAs {g.players[voter].name}, do you approve?")
