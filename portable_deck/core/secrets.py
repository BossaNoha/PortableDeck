"""Hidden slot references and private reads for the local player clients."""
from .actionerrors import ActionValidationError


def hidden_slot(game, slot, viewer):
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
    cards, index = hidden_slot(game, slot, viewer)
    if slot[0] == "pile" and viewer != slot[1]:
        raise ActionValidationError("access_denied", "Only the reserve owner can preview that slot.")
    return cards[index]
