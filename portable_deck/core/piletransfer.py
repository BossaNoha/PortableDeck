"""Whole and selected personal-pile transfers with immutable client choices."""
from dataclasses import dataclass
from .actionerrors import ActionValidationError


@dataclass(frozen=True)
class TransferPile:
    owner: int
    pile_index: int
    name: str
    card_count: int


def accessible_pile_options(game):
    return tuple(TransferPile(owner, index, f"{player.name} — {game.personal_pile_name(owner, index)}", len(cards))
                    for owner, player in enumerate(game.players)
                    for index, cards in enumerate(game.personal_piles[owner])
                    if game.can_access_personal_pile(owner, index))


def transfer_pile_options(game):
    choices = accessible_pile_options(game)
    targets = tuple(pile for pile in choices if pile.owner not in game.left_players)
    sources = tuple(pile for pile in choices if pile.card_count and any(
        (pile.owner, pile.pile_index) != (target.owner, target.pile_index) for target in targets))
    return sources, targets


def transfer_personal_pile(game, source_owner, source_pile, target_owner, target_pile):
    from .actionavailability import action_availability
    available = action_availability(game, "transfer_personal_pile")
    if not available.allowed:
        raise ActionValidationError(available.code, available.reason)
    return _transfer_after_validation(game, source_owner, source_pile, target_owner, target_pile)


def transfer_personal_cards(game, source_owner, source_pile, target_owner, target_pile, indices, expected_source=None):
    from .actionavailability import action_availability
    available = action_availability(game, "transfer_personal_cards")
    if not available.allowed:
        raise ActionValidationError(available.code, available.reason)
    return _transfer_after_validation(game, source_owner, source_pile, target_owner, target_pile,
                                      indices, expected_source, selected=True)


@dataclass(frozen=True)
class TransferSourceView:
    owner: int
    pile_index: int
    cards: tuple[str | None, ...]


def transfer_source_view(game, owner, pile_index, action="transfer_personal_cards"):
    from .actionavailability import action_availability
    if action not in {"return_personal_cards", "transfer_personal_cards", "take_personal_cards", "discard_personal_cards"}:
        raise ValueError("Choose a supported personal-card action.")
    available = action_availability(game, action)
    if not available.allowed:
        raise ActionValidationError(available.code, available.reason)
    _accessible_source(game, owner, pile_index)
    return TransferSourceView(owner, pile_index, game.visible_personal_cards(owner, pile_index, game.current_player_index))


def _accessible_source(game, owner, pile_index):
    if (type(owner) is not int or type(pile_index) is not int
            or not 0 <= owner < len(game.players) or not 0 <= pile_index < len(game.personal_piles[owner])):
        raise ActionValidationError("invalid_pile", "Choose a valid source pile.")
    if not game.can_access_personal_pile(owner, pile_index):
        raise ActionValidationError("access_denied", "You need access to the source pile.")
    return game.personal_piles[owner][pile_index]


def _selected_personal_indices(game, owner, pile, indices, expected_source):
    source = game.visible_personal_cards(owner, pile, game.current_player_index)
    indices = _selected_source_indices(source, indices, expected_source)
    game.require_personal_slot_access(owner, pile, range(indices[0], len(source)))
    return indices


def _selected_source_indices(source, indices, expected_source):
    if expected_source is not None and (not isinstance(expected_source, (list, tuple))
                                        or tuple(source) != tuple(expected_source)):
        raise ActionValidationError("stale_pile", "The source pile changed. Reopen the card selector.")
    if (not isinstance(indices, (list, tuple)) or not indices
            or any(type(index) is not int or not 0 <= index < len(source) for index in indices)
            or len(set(indices)) != len(indices)):
        raise ActionValidationError("invalid_selection", "Choose at least one distinct available source card.")
    return sorted(indices)


def take_personal_cards(game, owner, pile_index, indices, expected_source=None):
    from .actionavailability import action_availability
    available = action_availability(game, "take_personal_cards")
    if not available.allowed:
        raise ActionValidationError(available.code, available.reason)
    return _take_after_validation(game, owner, pile_index, indices, expected_source)


def _take_after_validation(game, owner, pile_index, indices, expected_source=None):
    source = _accessible_source(game, owner, pile_index)
    if not source:
        raise ActionValidationError("empty_pile", "The source pile is empty.")
    indices = _selected_personal_indices(game, owner, pile_index, indices, expected_source)
    cards = [source[index] for index in indices]
    for index in reversed(indices):
        del source[index]
    player = game.players[game.current_player_index]
    player.hand.extend(cards)
    game.log_action(player.name, "take_personal_cards", count=len(cards),
                    source=game.players[owner].name, source_pile=pile_index + 1)
    return len(cards)


def discard_personal_cards(game, owner, pile_index, indices, discard_pile_index=0,
                           personal=False, expected_source=None):
    from .actionavailability import action_availability
    available = action_availability(game, "discard_personal_cards")
    if not available.allowed:
        raise ActionValidationError(available.code, available.reason)
    return _discard_after_validation(game, owner, pile_index, indices, discard_pile_index, personal, expected_source)


def _discard_after_validation(game, owner, pile_index, indices, discard_pile_index=0,
                              personal=False, expected_source=None):
    from .discardvalidation import discard_destination
    source = _accessible_source(game, owner, pile_index)
    if not source:
        raise ActionValidationError("empty_pile", "The source pile is empty.")
    indices = _selected_personal_indices(game, owner, pile_index, indices, expected_source)
    target = discard_destination(game, discard_pile_index, personal)
    if target is None:
        raise ActionValidationError("invalid_pile", "Choose a valid discard destination.")
    cards = [source[index] for index in indices]
    for index in reversed(indices):
        del source[index]
    target.extend(cards)
    destination = (f"{game.players[game.current_player_index].name}'s discard {discard_pile_index + 1}"
                   if personal else f"Shared discard {discard_pile_index + 1}")
    game.log_action(game.players[game.current_player_index].name, "discard_personal_cards", count=len(cards),
                    source=game.players[owner].name, source_pile=pile_index + 1, destination=destination)
    return len(cards)


def _transfer_after_validation(game, source_owner, source_pile, target_owner, target_pile,
                               indices=None, expected_source=None, *, selected=False):
    for owner, index in ((source_owner, source_pile), (target_owner, target_pile)):
        if (type(owner) is not int or type(index) is not int or not 0 <= owner < len(game.players)
                or not 0 <= index < len(game.personal_piles[owner])):
            raise ActionValidationError("invalid_pile", "Choose valid source and destination piles.")
        if not game.can_access_personal_pile(owner, index):
            raise ActionValidationError("access_denied", "You need access to both personal piles.")
    if (source_owner, source_pile) == (target_owner, target_pile):
        raise ActionValidationError("same_pile", "Choose a different destination pile.")
    if target_owner in game.left_players:
        raise ActionValidationError("target_left", "The destination player has left the game.")
    source = game.personal_piles[source_owner][source_pile]
    target = game.personal_piles[target_owner][target_pile]
    if not source:
        raise ActionValidationError("empty_pile", "The source pile is empty.")
    if selected:
        indices = _selected_personal_indices(game, source_owner, source_pile, indices, expected_source)
    else:
        indices = list(range(len(source)))
        game.require_personal_slot_access(source_owner, source_pile, indices)
    moved = [source[index] for index in indices]
    rule = game.personal_pile_settings[target_owner][target_pile]
    merged = (moved + target if rule["ordered"] and rule["order_by"] == "time"
              and rule["new_card"] == "bottom" else target + moved)
    if rule["ordered"] and rule["order_by"] == "size":
        ordered = sorted(merged, key=game.personal_card_sort_key, reverse=rule["size_order"] == "down")
        if merged != ordered:
            raise ActionValidationError("ordering_conflict", "This transfer would break the destination's size order.")
    count = len(moved)
    game.require_personal_insert_access(target_owner, target_pile, count)
    target[:] = merged
    for index in reversed(indices):
        del source[index]
    game.log_action(game.players[game.current_player_index].name,
                    "transfer_personal_cards" if selected else "transfer_personal_pile", count=count,
                    source=game.players[source_owner].name, source_pile=source_pile + 1,
                    target=game.players[target_owner].name, target_pile=target_pile + 1)
    return count
