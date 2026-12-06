"""Serialization helpers for saving and restoring game sessions."""
import copy

from .cardinstance import assign_legacy_cards, pack_session_cards, unpack_session_cards
from .deck import Deck
from .player import Player


def export_session(game):
    """Return independent data containing the complete resumable game state."""
    state = {
        "secret_role_setup": game.secret_role_setup,
        "secret_role_assignments": game.secret_role_assignments,
        "named_resources": copy.deepcopy(game.named_resources),
        "token_bags": copy.deepcopy(game.token_bags),
        "card_states": copy.deepcopy(game.card_states),
        "reaction_turn": copy.deepcopy(game.reaction_turn),
        "group_round": copy.deepcopy(game.group_round),
        "secret_archive": copy.deepcopy(game.secret_archive),
        "allow_secret_archive": game.allow_secret_archive,
        "allow_insert_private_draw": game.allow_insert_private_draw,
        "allow_disguised_swap": game.allow_disguised_swap,
        "allow_blind_swap": game.allow_blind_swap,
        "allow_peek_hidden_slot": game.allow_peek_hidden_slot,
        "enable_team_pile_access": game.enable_team_pile_access,
        "enable_dealer_pile_access": game.enable_dealer_pile_access,
        "enable_flipping": game.enable_flipping, "allow_flip_hand": game.allow_flip_hand,
        "allow_flip_table": game.allow_flip_table, "allow_flip_player_cards": game.allow_flip_player_cards,
        "limit_table_rows": game.limit_table_rows, "limit_table_columns": game.limit_table_columns,
        "enable_table_limits": game.enable_table_limits,
        "max_table_rows": game.max_table_rows, "max_table_columns": game.max_table_columns,
        "enable_special_actions": game.enable_special_actions,
        "allow_insert_draw_deck": game.allow_insert_draw_deck,
        "allow_shuffle_draw_deck": game.allow_shuffle_draw_deck,
        "allow_draw_multiple_cards": game.allow_draw_multiple_cards,
        "allow_draw_to_hand_size": game.allow_draw_to_hand_size,
        "allow_reveal_to_table": game.allow_reveal_to_table,
        "allow_reveal_multiple_cards": game.allow_reveal_multiple_cards,
        "allow_place_draw_face_down": game.allow_place_draw_face_down,
        "allow_discard_draw_cards": game.allow_discard_draw_cards,
        "allow_deal_draw_to_personal_pile": game.allow_deal_draw_to_personal_pile,
        "allow_transfer_draw_cards": game.allow_transfer_draw_cards,
        "allow_draw_from_bottom": game.allow_draw_from_bottom,
        "allow_draw_random_cards": game.allow_draw_random_cards,
        "allow_return_table_cards": game.allow_return_table_cards,
        "allow_return_personal_cards": game.allow_return_personal_cards,
        "allow_deal_to_hand_size": game.allow_deal_to_hand_size,
        "allow_individual_deal_targets": game.allow_individual_deal_targets,
        "allow_deal_cards": game.allow_deal_cards,
        "allow_choose_deal_recipients": game.allow_choose_deal_recipients,
        "allow_individual_deal_counts": game.allow_individual_deal_counts,
        "allow_new_deal": game.allow_new_deal,
        "allow_shared_offer": game.allow_shared_offer,
        "pending_card_exchange": game.pending_card_exchange,
        "pending_shared_offer": game.pending_shared_offer,
        "allow_insert_discard_pile": game.allow_insert_discard_pile,
        "reset_chip_accounts_on_restart": game.reset_chip_accounts_on_restart,
        "enable_player_return": game.enable_player_return,
        "enable_player_leaving": game.enable_player_leaving, "leave_conditions": game.leave_conditions,
        "left_players": game.left_players,
        "enable_target_score": game.enable_target_score, "target_score": game.target_score,
        "enable_score_warning": game.enable_score_warning, "score_warning": game.score_warning,
        "score_alerts_seen": game.score_alerts_seen,
        "allow_reduce_score": game.allow_reduce_score,
        "allow_custom_score_changes": game.allow_custom_score_changes,
        "allow_hand_reordering": game.allow_hand_reordering,
        "allow_peek_draw_pile": game.allow_peek_draw_pile,
        "allow_search_draw_pile": game.allow_search_draw_pile,
        "allow_reorder_draw_peek": game.allow_reorder_draw_peek,
        "allow_bottom_draw_peek": game.allow_bottom_draw_peek,
        "allow_partial_pot_withdrawal": game.allow_partial_pot_withdrawal,
        "allow_split_pot": game.allow_split_pot,
        "configuration_info": game.configuration_info,
        "enable_cards_visibility": game.enable_cards_visibility,
        "cards_visibility": game.cards_visibility,
        "enable_interactions": game.enable_interactions,
        "interaction_options": game.interaction_options,
        "share_team_chips": game.share_team_chips,
        "share_team_score": game.share_team_score,
        "enable_team_score": game.enable_team_score,
        "team_scores": game.team_scores,
        "enable_roles_teams": game.enable_roles_teams,
        "enable_dealer": game.enable_dealer,
        "enable_teams": game.enable_teams,
        "team_count": game.team_count,
        "team_names": game.team_names,
        "player_teams": game.player_teams,
        "dealer_players": game.dealer_players,
        "enable_personal_piles": game.enable_personal_piles,
        "allow_transfer_personal_piles": game.allow_transfer_personal_piles,
        "allow_transfer_personal_cards": game.allow_transfer_personal_cards,
        "allow_take_whole_personal_pile": game.allow_take_whole_personal_pile,
        "allow_take_personal_cards": game.allow_take_personal_cards,
        "allow_discard_personal_cards": game.allow_discard_personal_cards,
        "allow_discard_whole_personal_pile": game.allow_discard_whole_personal_pile,
        "personal_pile_count": game.personal_pile_count,
        "unequal_personal_piles": game.unequal_personal_piles,
        "personal_pile_counts": game.personal_pile_counts,
        "personal_pile_settings": game.personal_pile_settings,
        "personal_piles": game.personal_piles,
        "enable_table": game.enable_table,
        "allow_choose_next_player": game.allow_choose_next_player,
        "enable_end_turn_hand_limit": game.enable_end_turn_hand_limit,
        "end_turn_hand_limit": game.end_turn_hand_limit,
        "enable_turn_draw_limit": game.enable_turn_draw_limit,
        "turn_draw_limit": game.turn_draw_limit,
        "enable_turn_play_limit": game.enable_turn_play_limit,
        "turn_play_limit": game.turn_play_limit,
        "require_draw_minimum_before_play": game.require_draw_minimum_before_play,
        "block_draw_after_play": game.block_draw_after_play,
        "enable_individual_play_limits": game.enable_individual_play_limits,
        "individual_play_limits": game.individual_play_limits,
        "enable_turn_draw_minimum": game.enable_turn_draw_minimum,
        "turn_draw_minimum": game.turn_draw_minimum,
        "enable_individual_draw_minimums": game.enable_individual_draw_minimums,
        "individual_draw_minimums": game.individual_draw_minimums,
        "waive_draw_minimum_when_empty": game.waive_draw_minimum_when_empty,
        "enable_individual_draw_limits": game.enable_individual_draw_limits,
        "individual_draw_limits": game.individual_draw_limits,
        "enable_individual_hand_limits": game.enable_individual_hand_limits,
        "individual_hand_limits": game.individual_hand_limits,
        "allow_reverse_turn_order": game.allow_reverse_turn_order,
        "allow_skip_next_player": game.allow_skip_next_player,
        "allow_play_multiple_cards": game.allow_play_multiple_cards,
        "allow_discard_multiple_cards": game.allow_discard_multiple_cards,
        "allow_take_multiple_cards": game.allow_take_multiple_cards,
        "allow_discard_multiple_table_cards": game.allow_discard_multiple_table_cards,
        "turn_direction": game.turn_direction,
        "enable_discard_pile": game.enable_discard_pile,
        "deck_path": game.deck.path,
        "draw_piles": game.draw_piles.snapshot(),
        "enable_draw_pile_setup": game.enable_draw_pile_setup,
        "deal_starting_hands_from_piles": game.deal_starting_hands_from_piles,
        "initial_hand_sources": game.initial_hand_sources,
        "enable_individual_initial_hands": game.enable_individual_initial_hands,
        "initial_hand_counts": game.initial_hand_counts,
        "enable_initial_personal_piles": game.enable_initial_personal_piles,
        "initial_personal_piles": game.initial_personal_piles,
        "enable_initial_table_cards": game.enable_initial_table_cards,
        "initial_table_card_count": game.initial_table_card_count,
        "initial_table_source": game.initial_table_source,
        "enable_initial_table_sources": game.enable_initial_table_sources,
        "initial_table_sources": game.initial_table_sources,
        "enable_initial_table_layout": game.enable_initial_table_layout,
        "initial_table_layout": game.initial_table_layout,
        "enable_initial_discard_piles": game.enable_initial_discard_piles,
        "initial_discard_piles": game.initial_discard_piles,
        "enable_linked_recycling": game.enable_linked_recycling,
        "draw_pile_recycling": game.draw_pile_recycling,
        "draw_pile_setup": game.draw_pile_setup,
        "deck_types": game.deck.types,
        "deck_cards": game.deck.cards,
        "remaining_deck": game.deck.flat_deck,
        "players": [{"name": player.name, "revealed_indices": sorted(player.revealed_indices), "hand": player.hand} for player in game.players],
        "discard_pile": game.discard_pile,
        "discard_piles": game.discard_piles,
        "personal_discard_piles": game.personal_discard_piles,
        "shared_discard_pile_count": game.shared_discard_pile_count,
        "personal_discard_pile_count": game.personal_discard_pile_count,
        "table_cards": game.table_cards,
        "current_player_index": game.current_player_index,
        "starting_player_mode": game.starting_player_mode,
        "starting_player_index": game.starting_player_index,
        "rotate_starting_player_on_restart": game.rotate_starting_player_on_restart,
        "starting_player_extra_cards": game.starting_player_extra_cards,
        "round_start_player_index": game.round_start_player_index,
        "history": game.history,
        "game_log": game.game_log,
        "cards_drawn_this_turn": game.cards_drawn_this_turn,
        "cards_played_this_turn": game.cards_played_this_turn,
        "discard_draws_this_turn": game.discard_draws_this_turn,
        "cards_per_player": game.cards_per_player,
        "score_enabled": game.score_enabled,
        "require_point_confirmation": game.require_point_confirmation,
        "scores": game.scores,
        "pending_point_request": game.pending_point_request,
        "allow_take_from_table": game.allow_take_from_table,
        "allow_move_table_card_to_discard": game.allow_move_table_card_to_discard,
        "allow_manual_table_cleanup": game.allow_manual_table_cleanup,
        "clear_table_on_round_end": game.clear_table_on_round_end,
        "allow_positioned_play": game.allow_positioned_play,
        "occupied_slot_action": game.occupied_slot_action,
        "enable_undo": game.enable_undo,
        "allow_move_cards_on_table": game.allow_move_cards_on_table,
        "allow_play_in_front_of_players": game.allow_play_in_front_of_players,
        "allow_draw_from_discard": game.allow_draw_from_discard,
        "draw_from_discard_mode": game.draw_from_discard_mode,
        "allow_face_down_table_cards": game.allow_face_down_table_cards,
        "allow_move_table_sequences": game.allow_move_table_sequences,
        "allow_recycle_discard_to_deck": game.allow_recycle_discard_to_deck,
        "enable_chip_accounts": game.enable_chip_accounts,
        "minimum_bet": game.minimum_bet,
        "starting_balance": game.starting_balance,
        "require_pot_withdrawal_confirmation": game.require_pot_withdrawal_confirmation,
        "chip_balances": game.chip_balances,
        "chip_pot": game.chip_pot,
        "pending_pot_withdrawal": game.pending_pot_withdrawal,
        "undo_stack": game.undo_stack,
    }
    return pack_session_cards(state)


def restore_session(game_class, state):
    """Restore independent game state without accessing session or deck files."""
    legacy_cards = "card_instances" not in state
    state = unpack_session_cards(state)
    game = game_class.__new__(game_class)
    from .secretroles import normalize_secret_role_setup, validate_secret_role_assignments
    game.secret_role_setup = normalize_secret_role_setup(state.get("secret_role_setup", {}), len(state["players"]))
    game.secret_role_assignments = state.get("secret_role_assignments", [])
    validate_secret_role_assignments(game.secret_role_setup, game.secret_role_assignments)
    from .groupchoices import restore_round
    game.group_round = restore_round(state.get("group_round"), len(state["players"]))
    game.secret_archive = state.get("secret_archive", [])
    if not isinstance(game.secret_archive, list) or any(not isinstance(card, str) for card in game.secret_archive):
        raise ValueError("Invalid saved secret archive.")
    game.allow_secret_archive = state.get("allow_secret_archive", False)
    if type(game.allow_secret_archive) is not bool:
        raise ValueError("Saved allow_secret_archive must be true or false")
    game.allow_insert_private_draw = state.get("allow_insert_private_draw", False)
    if type(game.allow_insert_private_draw) is not bool:
        raise ValueError("Saved allow_insert_private_draw must be true or false")
    game.allow_disguised_swap = state.get("allow_disguised_swap", False)
    if type(game.allow_disguised_swap) is not bool:
        raise ValueError("Saved allow_disguised_swap must be true or false")
    game.allow_blind_swap = state.get("allow_blind_swap", False)
    if type(game.allow_blind_swap) is not bool:
        raise ValueError("Saved allow_blind_swap must be true or false")
    game.allow_peek_hidden_slot = state.get("allow_peek_hidden_slot", False)
    if type(game.allow_peek_hidden_slot) is not bool:
        raise ValueError("Saved allow_peek_hidden_slot must be true or false")
    from .turnplaylimit import validate_turn_play_limit
    game.enable_turn_play_limit = state.get("enable_turn_play_limit", False)
    game.turn_play_limit = state.get("turn_play_limit", 1)
    validate_turn_play_limit(game.enable_turn_play_limit, game.turn_play_limit)
    from .turnplaylimit import validate_draw_before_play
    game.require_draw_minimum_before_play = state.get("require_draw_minimum_before_play", False)
    validate_draw_before_play(game.require_draw_minimum_before_play)
    from .turndrawlimit import validate_draw_after_play
    game.block_draw_after_play = state.get("block_draw_after_play", False)
    validate_draw_after_play(game.block_draw_after_play)
    game.cards_played_this_turn = state.get("cards_played_this_turn", 0)
    if type(game.cards_played_this_turn) is not int or game.cards_played_this_turn < 0:
        raise ValueError("Saved cards_played_this_turn must be a nonnegative whole number")
    from .turndrawlimit import validate_turn_draw_limit
    game.enable_turn_draw_limit = state.get("enable_turn_draw_limit", False)
    game.turn_draw_limit = state.get("turn_draw_limit", 1)
    validate_turn_draw_limit(game.enable_turn_draw_limit, game.turn_draw_limit)
    from .handlimit import validate_end_turn_hand_limit
    game.enable_end_turn_hand_limit = state.get("enable_end_turn_hand_limit", False)
    game.end_turn_hand_limit = state.get("end_turn_hand_limit", 7)
    validate_end_turn_hand_limit(game.enable_end_turn_hand_limit, game.end_turn_hand_limit)
    game.allow_choose_next_player = state.get("allow_choose_next_player", False)
    if not isinstance(game.allow_choose_next_player, bool):
        raise ValueError("Saved allow_choose_next_player must be true or false")
    game.allow_reverse_turn_order = state.get("allow_reverse_turn_order", False)
    if not isinstance(game.allow_reverse_turn_order, bool):
        raise ValueError("Saved allow_reverse_turn_order must be true or false")
    game.allow_skip_next_player = state.get("allow_skip_next_player", False)
    if not isinstance(game.allow_skip_next_player, bool):
        raise ValueError("Saved allow_skip_next_player must be true or false")
    game.allow_play_multiple_cards = state.get("allow_play_multiple_cards", False)
    if not isinstance(game.allow_play_multiple_cards, bool):
        raise ValueError("Saved allow_play_multiple_cards must be true or false")
    game.allow_discard_multiple_cards = state.get("allow_discard_multiple_cards", False)
    if not isinstance(game.allow_discard_multiple_cards, bool):
        raise ValueError("Saved allow_discard_multiple_cards must be true or false")
    game.allow_take_multiple_cards = state.get("allow_take_multiple_cards", False)
    if not isinstance(game.allow_take_multiple_cards, bool):
        raise ValueError("Saved allow_take_multiple_cards must be true or false")
    game.allow_discard_multiple_table_cards = state.get("allow_discard_multiple_table_cards", False)
    if not isinstance(game.allow_discard_multiple_table_cards, bool):
        raise ValueError("Saved allow_discard_multiple_table_cards must be true or false")
    game.allow_transfer_personal_cards = state.get("allow_transfer_personal_cards", False)
    if type(game.allow_transfer_personal_cards) is not bool:
        raise ValueError("Saved allow_transfer_personal_cards must be true or false")
    game.allow_transfer_personal_piles = state.get("allow_transfer_personal_piles", False)
    if not isinstance(game.allow_transfer_personal_piles, bool):
        raise ValueError("Saved allow_transfer_personal_piles must be true or false")
    game.allow_discard_personal_cards = state.get("allow_discard_personal_cards", False)
    if type(game.allow_discard_personal_cards) is not bool:
        raise ValueError("Saved allow_discard_personal_cards must be true or false")
    game.allow_take_personal_cards = state.get("allow_take_personal_cards", False)
    if type(game.allow_take_personal_cards) is not bool:
        raise ValueError("Saved allow_take_personal_cards must be true or false")
    game.allow_take_whole_personal_pile = state.get("allow_take_whole_personal_pile", False)
    if not isinstance(game.allow_take_whole_personal_pile, bool):
        raise ValueError("Saved allow_take_whole_personal_pile must be true or false")
    game.allow_discard_whole_personal_pile = state.get("allow_discard_whole_personal_pile", False)
    if not isinstance(game.allow_discard_whole_personal_pile, bool):
        raise ValueError("Saved allow_discard_whole_personal_pile must be true or false")
    game.turn_direction = state.get("turn_direction", 1)
    if type(game.turn_direction) is not int or game.turn_direction not in (-1, 1):
        raise ValueError("Saved turn_direction must be 1 or -1")
    if not game.allow_reverse_turn_order and game.turn_direction != 1:
        raise ValueError("Reverse direction requires allow_reverse_turn_order")
    game.enable_table = state.get("enable_table", True)
    game.enable_discard_pile = state.get("enable_discard_pile", True)
    original_deck = {"types": state.get("deck_types"), "cards": state.get("deck_cards")}
    game.deck = Deck.from_definition(original_deck, path=state.get("deck_path"))
    game.deck.flat_deck = state["remaining_deck"]
    game.players = []
    for saved_player in state["players"]:
        player = Player(saved_player["name"])
        player.revealed_indices = set(saved_player.get("revealed_indices", []))
        player.hand = saved_player["hand"]
        game.players.append(player)
    if not game.players:
        raise ValueError("Saved game has no players")
    from .drawpilesetup import normalize_draw_pile_setup
    game.enable_draw_pile_setup = state.get("enable_draw_pile_setup", False)
    if type(game.enable_draw_pile_setup) is not bool:
        raise ValueError("Saved enable_draw_pile_setup must be true or false")
    game.draw_pile_setup = normalize_draw_pile_setup(state.get("draw_pile_setup", []), len(game.players))
    from .drawpilesetup import normalize_hand_sources
    game.deal_starting_hands_from_piles = state.get("deal_starting_hands_from_piles", False)
    game.initial_hand_sources = normalize_hand_sources(game.deal_starting_hands_from_piles, state.get("initial_hand_sources", []), len(game.players))
    from .turnplaylimit import normalize_individual_play_limits
    game.enable_individual_play_limits = state.get("enable_individual_play_limits", False)
    game.individual_play_limits = normalize_individual_play_limits(game.enable_individual_play_limits,
        state.get("individual_play_limits", []), len(game.players))
    from .turndrawlimit import normalize_individual_draw_limits
    game.enable_individual_draw_limits = state.get("enable_individual_draw_limits", False)
    game.individual_draw_limits = normalize_individual_draw_limits(game.enable_individual_draw_limits,
        state.get("individual_draw_limits", []), len(game.players))
    from .turndrawminimum import validate_draw_bounds, normalize_individual_draw_minimums
    game.enable_individual_draw_minimums = state.get("enable_individual_draw_minimums", False)
    game.individual_draw_minimums = normalize_individual_draw_minimums(game.enable_individual_draw_minimums,
        state.get("individual_draw_minimums", []), len(game.players))
    game.enable_turn_draw_minimum = state.get("enable_turn_draw_minimum", False)
    game.turn_draw_minimum = state.get("turn_draw_minimum", 1)
    from .turndrawminimum import validate_empty_draw_waiver
    game.waive_draw_minimum_when_empty = state.get("waive_draw_minimum_when_empty", False)
    validate_empty_draw_waiver(game.waive_draw_minimum_when_empty)
    validate_draw_bounds(game.enable_turn_draw_minimum, game.turn_draw_minimum, game.enable_turn_draw_limit,
        game.turn_draw_limit, game.enable_individual_draw_limits, game.individual_draw_limits, len(game.players),
        game.enable_individual_draw_minimums, game.individual_draw_minimums)
    from .handlimit import normalize_individual_hand_limits
    game.enable_individual_hand_limits = state.get("enable_individual_hand_limits", False)
    game.individual_hand_limits = normalize_individual_hand_limits(game.enable_individual_hand_limits,
        state.get("individual_hand_limits", []), len(game.players))
    from .initialhands import normalize_initial_hand_counts
    game.enable_individual_initial_hands = state.get("enable_individual_initial_hands", False)
    game.initial_hand_counts = normalize_initial_hand_counts(
        game.enable_individual_initial_hands, state.get("initial_hand_counts", []), len(game.players))
    from .drawpiles import DrawPiles
    game.draw_piles = DrawPiles(game.deck.draw_pile, len(game.players))
    if "draw_piles" in state:
        game.draw_piles.restore(state["draw_piles"])
    game.shared_discard_pile_count = state.get("shared_discard_pile_count", 1)
    game.personal_discard_pile_count = state.get("personal_discard_pile_count", 0)
    game.discard_piles = state.get("discard_piles", [state.get("discard_pile", [])])
    game.personal_discard_piles = state.get(
        "personal_discard_piles",
        [[] for _ in game.players],
    )
    game.ensure_discard_pile_state()
    game.table_cards = state.get("table_cards", [])
    game.current_player_index = state["current_player_index"]
    if not 0 <= game.current_player_index < len(game.players):
        raise ValueError("Saved game has an invalid current player")
    from .startingplayer import validate_starting_player
    from .startingplayer import validate_starter_rotation
    game.rotate_starting_player_on_restart = state.get("rotate_starting_player_on_restart", False)
    validate_starter_rotation(game.rotate_starting_player_on_restart)
    from .initialhands import validate_starter_extra_cards
    game.starting_player_extra_cards = state.get("starting_player_extra_cards", 0)
    validate_starter_extra_cards(game.starting_player_extra_cards)
    game.starting_player_mode = state.get("starting_player_mode", "first")
    game.starting_player_index = state.get("starting_player_index", 0)
    validate_starting_player(game.starting_player_mode, game.starting_player_index, len(game.players))
    game.round_start_player_index = state.get("round_start_player_index", 0)
    if type(game.round_start_player_index) is not int or not 0 <= game.round_start_player_index < len(game.players):
        raise ValueError("Saved round starting player is invalid.")
    game.history = state["history"]
    game.game_log = state.get("game_log", state.get("gui_log", []))
    game.discard_draws_this_turn = state.get("discard_draws_this_turn", 0)
    if type(game.discard_draws_this_turn) is not int or game.discard_draws_this_turn < 0:
        raise ValueError("Saved discard_draws_this_turn must be a nonnegative whole number")
    game.cards_drawn_this_turn = state["cards_drawn_this_turn"]
    if type(game.cards_drawn_this_turn) is not int or game.cards_drawn_this_turn < 0:
        raise ValueError("Saved cards_drawn_this_turn must be a nonnegative whole number")
    game.cards_per_player = state.get("cards_per_player")
    game.allow_reduce_score = state.get("allow_reduce_score", False)
    game.allow_bottom_draw_peek = state.get("allow_bottom_draw_peek", False)
    if type(game.allow_bottom_draw_peek) is not bool:
        raise ValueError("Saved allow_bottom_draw_peek must be true or false")
    game.allow_reorder_draw_peek = state.get("allow_reorder_draw_peek", False)
    if type(game.allow_reorder_draw_peek) is not bool:
        raise ValueError("Saved allow_reorder_draw_peek must be true or false")
    game.allow_new_deal = state.get("allow_new_deal", False)
    if type(game.allow_new_deal) is not bool:
        raise ValueError("Saved allow_new_deal must be true or false")
    game.allow_search_draw_pile = state.get("allow_search_draw_pile", False)
    if type(game.allow_search_draw_pile) is not bool:
        raise ValueError("Saved allow_search_draw_pile must be true or false")
    game.allow_peek_draw_pile = state.get("allow_peek_draw_pile", False)
    if type(game.allow_peek_draw_pile) is not bool:
        raise ValueError("Saved allow_peek_draw_pile must be true or false")
    game.allow_hand_reordering = state.get("allow_hand_reordering", False)
    if type(game.allow_hand_reordering) is not bool:
        raise ValueError("Saved allow_hand_reordering must be true or false")
    game.allow_custom_score_changes = state.get("allow_custom_score_changes", False)
    if type(game.allow_custom_score_changes) is not bool:
        raise ValueError("Saved allow_custom_score_changes must be true or false")
    game.score_enabled = state.get("score_enabled", False)
    game.require_point_confirmation = state.get("require_point_confirmation", False)
    game.scores = state.get("scores", [0 for _ in game.players])
    game.pending_point_request = state.get("pending_point_request")
    game.allow_take_from_table = state.get("allow_take_from_table", False)
    game.allow_move_table_card_to_discard = state.get("allow_move_table_card_to_discard", False)
    game.allow_manual_table_cleanup = state.get("allow_manual_table_cleanup", False)
    game.clear_table_on_round_end = state.get("clear_table_on_round_end", False)
    game.allow_positioned_play = state.get("allow_positioned_play", False)
    game.occupied_slot_action = state.get("occupied_slot_action", "invalid")
    game.enable_undo = state.get("enable_undo", False)
    game.allow_move_cards_on_table = state.get("allow_move_cards_on_table", False)
    game.allow_play_in_front_of_players = state.get("allow_play_in_front_of_players", False)
    game.allow_draw_from_discard = state.get("allow_draw_from_discard", False)
    saved_discard_mode = state.get("draw_from_discard_mode", "top")
    game.draw_from_discard_mode = saved_discard_mode if saved_discard_mode in {"top", "any"} else "top"
    game.allow_face_down_table_cards = state.get("allow_face_down_table_cards", False)
    game.allow_move_table_sequences = state.get("allow_move_table_sequences", False)
    game.allow_recycle_discard_to_deck = state.get("allow_recycle_discard_to_deck", False)
    # These options require positioned table state, including in older saves.
    game.allow_positioned_play = bool(
        game.allow_positioned_play or game.allow_face_down_table_cards or game.allow_move_table_sequences
    )
    game.allow_move_cards_on_table = bool(
        game.allow_move_cards_on_table or game.allow_move_table_sequences
    )
    game.reset_chip_accounts_on_restart = state.get("reset_chip_accounts_on_restart", True)
    game.enable_chip_accounts = state.get("enable_chip_accounts", False)
    game.allow_split_pot = state.get("allow_split_pot", False)
    if type(game.allow_split_pot) is not bool:
        raise ValueError("Saved allow_split_pot must be true or false")
    game.allow_partial_pot_withdrawal = state.get("allow_partial_pot_withdrawal", False)
    if type(game.allow_partial_pot_withdrawal) is not bool:
        raise ValueError("Saved allow_partial_pot_withdrawal must be true or false")
    game.minimum_bet = state.get("minimum_bet", 1)
    game.starting_balance = state.get("starting_balance", 100)
    game.require_pot_withdrawal_confirmation = state.get(
        "require_pot_withdrawal_confirmation", False
    )
    game.chip_balances = state.get(
        "chip_balances",
        [game.starting_balance if game.enable_chip_accounts else 0 for _ in game.players],
    )
    game.chip_pot = state.get("chip_pot", 0)
    game.pending_pot_withdrawal = state.get("pending_pot_withdrawal")
    if isinstance(game.pending_pot_withdrawal, dict) and "amount" in game.pending_pot_withdrawal:
        from .chipvalidation import pot_amount_error
        error = pot_amount_error(game, game.pending_pot_withdrawal["amount"])
        if error:
            raise ValueError(str(error))
    if isinstance(game.pending_pot_withdrawal, dict) and "payouts" in game.pending_pot_withdrawal:
        from .chipvalidation import pot_split_error
        error = pot_split_error(game, game.pending_pot_withdrawal["payouts"])
        if error:
            raise ValueError(str(error))
    game.undo_stack = state.get("undo_stack", [])

    game.normalize_table_positions()

    if game.cards_per_player is None:
        drawn = sum(
            entry.get("count", 0)
            for entry in game.history
            if entry.get("action") == "draw_multiple"
        ) + game.cards_drawn_this_turn
        cards_in_play = (
            sum(len(player.hand) for player in game.players)
            + sum(len(pile) for _, pile in game.all_discard_piles())
            + len(game.table_cards)
        )
        dealt_cards = cards_in_play - drawn
        game.cards_per_player = (
            dealt_cards // len(game.players)
            if dealt_cards >= 0 and dealt_cards % len(game.players) == 0
            else 0
        )
    legacy_count = game.personal_discard_pile_count
    game.initialize_personal_piles(
        state.get("enable_personal_piles", legacy_count > 0),
        state.get("personal_pile_count", legacy_count or 1),
        state.get("personal_pile_settings", []),
        state.get("unequal_personal_piles", False),
        state.get("personal_pile_counts"),
        state.get("enable_team_pile_access", False), state.get("enable_dealer_pile_access", False),
    )
    from .initialpersonalpiles import normalize_initial_personal_piles
    game.enable_initial_personal_piles = state.get("enable_initial_personal_piles", False)
    game.initial_personal_piles = normalize_initial_personal_piles(
        game.enable_initial_personal_piles, state.get("initial_personal_piles", []), game.personal_pile_counts)
    if "personal_piles" in state:
        game.personal_piles = state["personal_piles"]
    elif legacy_count:
        game.personal_piles = game.personal_discard_piles
        game.personal_discard_piles = [[] for _ in game.players]
        game.personal_discard_pile_count = 0
        game.ensure_discard_pile_state()
        for snapshot in game.undo_stack:
            snapshot["personal_piles"] = snapshot.get("personal_discard_piles", game.personal_piles)
            snapshot["personal_discard_piles"] = [[] for _ in game.players]
    if (not isinstance(game.personal_piles, list) or len(game.personal_piles) != len(game.players)
            or any(not isinstance(group, list) or len(group) != game.personal_pile_counts[owner]
                   or any(not isinstance(pile, list) or any(not isinstance(card, str) for card in pile)
                          for pile in group) for owner, group in enumerate(game.personal_piles))):
        raise ValueError("Saved personal piles do not match the player and pile counts.")
    from .initialdiscards import normalize_initial_discards
    game.enable_initial_discard_piles = state.get("enable_initial_discard_piles", False)
    game.initial_discard_piles = normalize_initial_discards(
        game.enable_initial_discard_piles, state.get("initial_discard_piles", []), game.shared_discard_pile_count)
    from .initialtable import validate_initial_table
    game.enable_initial_table_cards = state.get("enable_initial_table_cards", False)
    game.initial_table_card_count = state.get("initial_table_card_count", 0)
    game.initial_table_source = state.get("initial_table_source", "main")
    from .initialtable import normalize_initial_table_sources
    game.enable_initial_table_sources = state.get("enable_initial_table_sources", False)
    game.initial_table_sources = normalize_initial_table_sources(game.enable_initial_table_sources,
        state.get("initial_table_sources", []), game.initial_table_card_count)
    from .initialtable import normalize_initial_table_layout
    game.enable_initial_table_layout = state.get("enable_initial_table_layout", False)
    game.initial_table_layout = normalize_initial_table_layout(game.enable_initial_table_layout,
        state.get("initial_table_layout", []), game.initial_table_card_count)
    validate_initial_table(game.enable_initial_table_cards, game.initial_table_card_count, game.initial_table_source)
    game.initialize_roles_teams(state.get("enable_roles_teams", False), state.get("enable_dealer", False),
                                state.get("enable_teams", False), state.get("team_count", 1),
                                state.get("team_names", []), state.get("player_teams"), state.get("dealer_players"))
    game.initialize_cards_visibility(state.get("enable_cards_visibility", False), state.get("cards_visibility", []))
    game.initialize_interactions(state.get("enable_interactions", False), state.get("interaction_options", {}))
    game.initialize_team_resources(state.get("share_team_chips", False), state.get("share_team_score", False), state.get("enable_team_score", False))
    game.team_scores.update(state.get("team_scores", {}))
    game.initialize_table_limits(state.get("enable_table_limits", False), state.get("max_table_rows", 3), state.get("max_table_columns", 5), state.get("limit_table_rows", True), state.get("limit_table_columns", True))
    game.initialize_flipping(state.get("enable_flipping", False), state.get("allow_flip_hand", False),
                             state.get("allow_flip_table", False), state.get("allow_flip_player_cards", False))
    game.allow_return_personal_cards = state.get("allow_return_personal_cards", False)
    if type(game.allow_return_personal_cards) is not bool:
        raise ValueError("allow_return_personal_cards must be true or false")
    game.allow_return_table_cards = state.get("allow_return_table_cards", False)
    if type(game.allow_return_table_cards) is not bool:
        raise ValueError("allow_return_table_cards must be true or false")
    game.allow_draw_random_cards = state.get("allow_draw_random_cards", False)
    if type(game.allow_draw_random_cards) is not bool:
        raise ValueError("allow_draw_random_cards must be true or false")
    game.allow_draw_from_bottom = state.get("allow_draw_from_bottom", False)
    if type(game.allow_draw_from_bottom) is not bool:
        raise ValueError("allow_draw_from_bottom must be true or false")
    game.allow_transfer_draw_cards = state.get("allow_transfer_draw_cards", False)
    if type(game.allow_transfer_draw_cards) is not bool:
        raise ValueError("allow_transfer_draw_cards must be true or false")
    game.allow_deal_draw_to_personal_pile = state.get("allow_deal_draw_to_personal_pile", False)
    if type(game.allow_deal_draw_to_personal_pile) is not bool:
        raise ValueError("allow_deal_draw_to_personal_pile must be true or false")
    game.allow_discard_draw_cards = state.get("allow_discard_draw_cards", False)
    if type(game.allow_discard_draw_cards) is not bool:
        raise ValueError("allow_discard_draw_cards must be true or false")
    game.allow_place_draw_face_down = state.get("allow_place_draw_face_down", False)
    if type(game.allow_place_draw_face_down) is not bool:
        raise ValueError("allow_place_draw_face_down must be true or false")
    game.allow_reveal_multiple_cards = state.get("allow_reveal_multiple_cards", False)
    if type(game.allow_reveal_multiple_cards) is not bool:
        raise ValueError("allow_reveal_multiple_cards must be true or false")
    game.allow_reveal_to_table = state.get("allow_reveal_to_table", False)
    if type(game.allow_reveal_to_table) is not bool:
        raise ValueError("allow_reveal_to_table must be true or false")
    game.allow_individual_deal_counts = state.get("allow_individual_deal_counts", False)
    if type(game.allow_individual_deal_counts) is not bool:
        raise ValueError("allow_individual_deal_counts must be true or false")
    game.allow_choose_deal_recipients = state.get("allow_choose_deal_recipients", False)
    if type(game.allow_choose_deal_recipients) is not bool:
        raise ValueError("allow_choose_deal_recipients must be true or false")
    game.allow_individual_deal_targets = state.get("allow_individual_deal_targets", False)
    if type(game.allow_individual_deal_targets) is not bool:
        raise ValueError("allow_individual_deal_targets must be true or false")
    game.allow_deal_to_hand_size = state.get("allow_deal_to_hand_size", False)
    if type(game.allow_deal_to_hand_size) is not bool:
        raise ValueError("allow_deal_to_hand_size must be true or false")
    game.allow_draw_to_hand_size = state.get("allow_draw_to_hand_size", False)
    if type(game.allow_draw_to_hand_size) is not bool:
        raise ValueError("allow_draw_to_hand_size must be true or false")
    game.initialize_special_actions(state.get("enable_special_actions", False), state.get("allow_insert_draw_deck", False), state.get("allow_insert_discard_pile", False), state.get("allow_shuffle_draw_deck", False), state.get("allow_draw_multiple_cards", False), state.get("allow_deal_cards", False), state.get("allow_shared_offer", False))
    game.initialize_leaving(state.get("enable_player_leaving", False), state.get("leave_conditions", {}), state.get("enable_player_return", False))
    game.left_players = state.get("left_players", [])
    if any(not isinstance(i, int) or isinstance(i, bool) or not 0 <= i < len(game.players) for i in game.left_players):
        raise ValueError("Invalid departed player index.")
    game.initialize_score_limits(state.get("enable_target_score", False), state.get("target_score", 100),
                                 state.get("enable_score_warning", False), state.get("score_warning", 80))
    game.score_alerts_seen = state.get("score_alerts_seen", {})
    game.configuration_info = state.get("configuration_info", {"name": "Unknown", "modified": None})
    from .cardexchange import restore_card_exchange
    game.pending_card_exchange = restore_card_exchange(game, state.get("pending_card_exchange"))
    from .sharedoffer import restore_shared_offer
    game.pending_shared_offer = restore_shared_offer(game, state.get("pending_shared_offer"))
    from .drawrecycling import normalize_recycling
    game.enable_linked_recycling = state.get("enable_linked_recycling", False)
    if type(game.enable_linked_recycling) is not bool:
        raise ValueError("Saved enable_linked_recycling must be true or false")
    game.draw_pile_recycling = normalize_recycling(state.get("draw_pile_recycling", {}), game.draw_pile_setup, game.shared_discard_pile_count, game.personal_discard_pile_count)
    game.apply_feature_settings()
    from .initialtable import validate_custom_table_geometry
    validate_custom_table_geometry(game)
    from .initialtable import validate_custom_table_sources
    validate_custom_table_sources(game)
    game.named_resources = copy.deepcopy(state.get("named_resources", {}))
    game.token_bags = copy.deepcopy(state.get("token_bags", {}))
    game.card_states = state.get("card_states", {})
    game.reaction_turn = state.get("reaction_turn", None)
    if legacy_cards:
        assign_legacy_cards(game)
    game.ensure_initial_log()
    return game
