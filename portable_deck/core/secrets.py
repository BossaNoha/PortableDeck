"""Hidden slot references and private reads for the local player clients."""
from .actionerrors import ActionValidationError


def hidden_slot(game, slot):
    """Return backing storage and index for a slot hidden from every player."""
    if not isinstance(slot, (list, tuple)) or not slot:
        raise ActionValidationError("invalid_slot", "Choose a hidden slot.")
    kind, *indices = slot
    if any(type(index) is not int or index < 0 for index in indices):
        raise ActionValidationError("invalid_slot", "Choose a hidden slot.")
    if kind == "table" and len(indices) == 1 and game.enable_table:
        index, = indices
        if index < len(game.table_cards) and not game.table_cards[index].get("face_up", True):
            return game.table_cards[index], "card"
    if kind == "pile" and len(indices) == 3 and game.enable_table and game.enable_personal_piles:
        owner, pile, index = indices
        if owner < len(game.players) and pile < len(game.personal_piles[owner]):
            cards = game.personal_piles[owner][pile]
            if index < len(cards) and not any(game.personal_card_visible(owner, pile, index, other)
                                              for other in game.active_player_indices()):
                return cards, index
    raise ActionValidationError("invalid_slot", "Choose an occupied hidden slot.")


def peek_hidden_slot(game, slot, viewer):
    if type(viewer) is not int or viewer != game.current_player_index:
        raise ActionValidationError("access_denied", "Only the active viewer can open a private preview.")
    cards, index = hidden_slot(game, slot)
    if slot[0] == "pile" and viewer != slot[1]:
        raise ActionValidationError("access_denied", "Only the reserve owner can preview that slot.")
    return cards[index]


def swap_hidden_slots(game, first, second, *, disguised=False, swap=True):
    if type(swap) is not bool:
        raise ActionValidationError("invalid_choice", "Choose whether to swap.")
    left, left_index = hidden_slot(game, first)
    right, right_index = hidden_slot(game, second)
    if left is right and left_index == right_index:
        raise ActionValidationError("same_slot", "Choose two distinct hidden slots.")
    for slot in (first, second):
        if slot[0] == "pile":
            owner, pile, index = slot[1:]
            game.require_personal_slot_access(owner, pile, (index,))
            rule = game.personal_pile_settings[owner][pile]
            if rule["ordered"] and rule["order_by"] == "size":
                raise ActionValidationError("ordering_conflict", "Blind swaps require slots without size ordering.")
    if swap:
        left[left_index], right[right_index] = right[right_index], left[left_index]
    game.log_action(game.players[game.current_player_index].name, "disguised_swap" if disguised else "blind_swap")
    return True


def archive_card(game, index):
    player = game.players[game.current_player_index]
    card = player.play_card(index + 1)
    game.secret_archive.append(card)
    game.log_action(player.name, "archive_card")
    return True


def mix_archive(game, draw_pile_id):
    from random import shuffle
    from .drawpiles import resolve_draw_pile
    pile = resolve_draw_pile(game, draw_pile_id)
    if not game.secret_archive:
        raise ActionValidationError("empty_archive", "The hidden archive is empty.")
    count = len(game.secret_archive)
    pile.cards.extend(game.secret_archive)
    shuffle(pile.cards)
    game.secret_archive.clear()
    game.log_action(game.players[game.current_player_index].name, "mix_archive", count=count)
    return count
