"""Check a new-game deck and starting-hand capacity without widgets."""
import os

from ..core.deck import Deck
from ..core.deckcapacity import DeckCapacity, deck_capacity, validate_deal_counts
from ..core.game import Game
from ..core.drawpilesetup import starting_card_requirement
from .settings import resolve_deck_path


def check_deck(path, players, cards_per_player, pile_settings=None):
    """Check main capacity and all configured hand sources without starting a game."""
    validate_deal_counts(players, cards_per_player)
    path = os.fspath(path).strip()
    if not path:
        raise ValueError("Choose a deck file first.")
    deck = Deck(resolve_deck_path(path))
    if pile_settings is None:
        return deck_capacity(deck, players, cards_per_player)
    keys = ("enable_draw_pile_setup", "draw_pile_setup",
            "deal_starting_hands_from_piles", "initial_hand_sources",
            "enable_initial_personal_piles", "initial_personal_piles", "enable_table",
            "enable_personal_piles", "personal_pile_count", "unequal_personal_piles", "personal_pile_counts",
            "enable_initial_table_cards", "initial_table_card_count", "initial_table_source",
            "enable_table_limits", "max_table_rows", "max_table_columns", "limit_table_rows",
            "limit_table_columns", "allow_play_in_front_of_players",
            "enable_discard_pile", "shared_discard_pile_count",
            "enable_initial_discard_piles", "initial_discard_piles",
            "enable_individual_initial_hands", "initial_hand_counts",
            "starting_player_mode", "starting_player_index", "starting_player_extra_cards")
    game = Game(players, deck, **{key: pile_settings[key] for key in keys if key in pile_settings})
    required = starting_card_requirement(game, cards_per_player)
    return DeckCapacity(players, cards_per_player, len(deck.flat_deck), required)
