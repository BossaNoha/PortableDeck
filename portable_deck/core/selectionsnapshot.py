"""Opaque, transient collection markers for client selection synchronization."""
from dataclasses import dataclass
from uuid import uuid4
from .cardinstance import encode_cards


@dataclass(frozen=True)
class SelectionSnapshot:
    session: str
    owner: int
    hand_revision: str
    table_revision: str
    hand_count: int
    table_count: int

    def contains(self, location, index):
        """Check a selectable index without needing card collection access."""
        if not isinstance(index, int) or isinstance(index, bool):
            return False
        if location == "hand":
            return 0 <= index < self.hand_count
        if location == "table":
            return 0 <= index < self.table_count
        return False


class _CollectionMarkers:
    """Private core cache; never serialized or sent to a client."""
    def __init__(self):
        self.session = uuid4().hex
        self.hands = {}
        self.table = None

    @staticmethod
    def updated(previous, values):
        values = encode_cards(values)
        if previous is not None and previous[0] == values:
            return previous
        return values, uuid4().hex


def build_selection_snapshot(game):
    """Expose counts and random change markers, never card values or hashes.

    Compare authoritative collections inside the core, including direct model
    changes and Undo. This cache is independent of gameplay state and saves.
    """
    markers = getattr(game, "_selection_markers", None)
    if markers is None:
        markers = game._selection_markers = _CollectionMarkers()
    owner = game.current_player_index
    hand = game.players[owner].hand
    markers.hands[owner] = markers.updated(markers.hands.get(owner), hand)
    markers.table = markers.updated(markers.table, game.table_cards)
    return SelectionSnapshot(markers.session, owner, markers.hands[owner][1],
                             markers.table[1], len(hand), len(game.table_cards))


def invalidate_hand_snapshot(game, owner):
    """Invalidate cached selection after a positional move, even for equal labels."""
    markers = getattr(game, "_selection_markers", None)
    if markers is not None:
        markers.hands.pop(owner, None)
