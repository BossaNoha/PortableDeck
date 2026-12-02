"""Private, two-party card offers with atomic settlement after both consent."""
import copy
from dataclasses import dataclass
from uuid import uuid4

from .actionerrors import ActionValidationError as Error

def selected_indices(indices, hand):
    if (not isinstance(indices, (list, tuple)) or not indices
            or any(type(i) is not int or not 0 <= i < len(hand) for i in indices)
            or len(set(indices)) != len(indices)):
        raise Error("invalid_selection", "Choose at least one distinct available hand card.")
    return sorted(indices)


def exchange_is_stale(game, exchange):
    for role, snapshot in (("requester", "offer_hand"), ("target", "return_hand")):
        player = exchange[role]
        if player not in game.active_player_indices():
            return True
        if snapshot in exchange and game.players[player].hand != exchange[snapshot]:
            return True
    return False


def exchange_action_error(game, action):
    exchange = game.pending_card_exchange
    if exchange is None:
        return Error("no_card_exchange", "No card exchange is pending.")
    actor = game.current_player_index
    if actor not in (exchange["requester"], exchange["target"]) or actor not in game.active_player_indices():
        return Error("not_exchange_participant", "Only the two participants can review or cancel this exchange.")
    if action == "cancel_card_exchange":
        return None
    if not game.interaction_allowed("request_card_exchange"):
        return Error("action_disabled", "Card exchanges are disabled.")
    if exchange_is_stale(game, exchange):
        return Error("stale_exchange", "The committed hand changed. Cancel this exchange and start again.")
    expected = "target" if action == "respond_card_exchange" else "requester"
    stage = "offered" if action == "respond_card_exchange" else "returned"
    if actor != exchange[expected] or exchange["stage"] != stage:
        return Error("exchange_not_ready", "Wait for the other participant's response on their turn.")
    if game.pending_shared_offer or game.pending_point_request or game.pending_pot_withdrawal:
        return Error("confirmation_required", "Complete the pending offer or confirmation first.")
    return None


def _matching_exchange(game, exchange_id):
    exchange = game.pending_card_exchange
    if not isinstance(exchange_id, str) or exchange is None or exchange_id != exchange["id"]:
        raise Error("stale_exchange", "Reopen the current exchange before responding.")
    return exchange


def _request_exchange(game, target, indices):
    from .interactions import interaction_target_error
    error = interaction_target_error(game, "request_card_exchange", target)
    if error:
        raise error
    actor = game.current_player_index
    hand = game.players[actor].hand
    indices = selected_indices(indices, hand)
    game.pending_card_exchange = {
        "id": uuid4().hex, "requester": actor, "target": target, "stage": "offered",
        "offer_hand": list(hand), "offer_indices": indices,
    }
    game.log_action(game.players[actor].name, "card_exchange_offered",
                    target=game.players[target].name, count=len(indices))
    return True


def _respond_exchange(game, exchange_id, indices):
    exchange = _matching_exchange(game, exchange_id)
    hand = game.players[exchange["target"]].hand
    indices = selected_indices(indices, hand)
    exchange.update(stage="returned", return_hand=list(hand), return_indices=indices)
    game.log_action(game.players[exchange["target"]].name, "card_exchange_returned",
                    target=game.players[exchange["requester"]].name, count=len(indices))
    return True


def _accept_exchange(game, exchange_id):
    exchange = _matching_exchange(game, exchange_id)
    first, second = game.players[exchange["requester"]], game.players[exchange["target"]]
    offered = [first.hand[i] for i in exchange["offer_indices"]]
    returned = [second.hand[i] for i in exchange["return_indices"]]
    for player, indices in ((first, exchange["offer_indices"]), (second, exchange["return_indices"])):
        for i in reversed(indices):
            player.play_card(i + 1)
    for card in returned:
        first.draw_card(card)
    for card in offered:
        second.draw_card(card)
    game.pending_card_exchange = None
    game.log_action(first.name, "card_exchange_completed", target=second.name,
                    offered_count=len(offered), returned_count=len(returned))
    return True


def _cancel_exchange(game, exchange_id):
    exchange = _matching_exchange(game, exchange_id)
    game.pending_card_exchange = None
    game.log_action(game.players[game.current_player_index].name, "card_exchange_cancelled")
    return True


@dataclass(frozen=True)
class CardExchangeView:
    active: bool
    exchange_id: str = ""
    requester: int | None = None
    target: int | None = None
    stage: str = ""
    offered: tuple[str, ...] = ()
    returned: tuple[str, ...] = ()
    hand: tuple[str, ...] = ()
    can_respond: bool = False
    can_accept: bool = False
    can_cancel: bool = False
    message: str = ""


def card_exchange_view(game):
    exchange = game.pending_card_exchange
    if exchange is None:
        return CardExchangeView(False)
    actor = game.current_player_index
    if actor not in (exchange["requester"], exchange["target"]):
        return CardExchangeView(True, message="A card exchange is awaiting the two participants.")
    offered = tuple(exchange["offer_hand"][i] for i in exchange["offer_indices"])
    returned = tuple(exchange["return_hand"][i] for i in exchange.get("return_indices", []))
    stale = exchange_is_stale(game, exchange)
    message = ("The committed hand changed. Cancel and start again." if stale else
               "The recipient chooses a return offer on their turn." if exchange["stage"] == "offered" else
               "The requester reviews both offers and accepts on their turn.")
    return CardExchangeView(True, exchange["id"], exchange["requester"], exchange["target"],
                            exchange["stage"], offered, returned, tuple(game.players[actor].hand),
                            exchange_action_error(game, "respond_card_exchange") is None,
                            exchange_action_error(game, "accept_card_exchange") is None,
                            exchange_action_error(game, "cancel_card_exchange") is None, message)


def expire_changed_exchange(game):
    exchange = getattr(game, "pending_card_exchange", None)
    if exchange is not None and exchange_is_stale(game, exchange):
        game.pending_card_exchange = None
        game.log_action(game.players[game.current_player_index].name, "card_exchange_expired")


def restore_card_exchange(game, exchange):
    if exchange is None:
        return None
    try:
        required = {"id", "requester", "target", "stage", "offer_hand", "offer_indices"}
        if not isinstance(exchange, dict) or exchange.get("stage") not in {"offered", "returned"}:
            raise ValueError()
        if exchange["stage"] == "returned":
            required |= {"return_hand", "return_indices"}
        if set(exchange) != required or not game.interaction_allowed("request_card_exchange"):
            raise ValueError()
        if not isinstance(exchange["id"], str) or not exchange["id"]:
            raise ValueError()
        participants = [exchange["requester"], exchange["target"]]
        if (any(type(i) is not int or i not in game.active_player_indices() for i in participants)
                or participants[0] == participants[1]):
            raise ValueError()
        for hand, indices in [("offer_hand", "offer_indices")] + (
                [("return_hand", "return_indices")] if exchange["stage"] == "returned" else []):
            if not isinstance(exchange[hand], list) or selected_indices(exchange[indices], exchange[hand]) != exchange[indices]:
                raise ValueError()
        if exchange_is_stale(game, exchange):
            raise ValueError()
    except (ValueError, KeyError, TypeError, Error) as error:
        raise ValueError("Invalid saved card exchange.") from error
    return copy.deepcopy(exchange)
