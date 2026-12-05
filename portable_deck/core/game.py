#game.py
from .gamelog import GameLog
from .deck import Deck
from .player import Player
from .gamechipactions import ChipBankActions
from .gametable import GameTableActions
from .gamescoring import GameScoringActions
from .gameundo import GameUndoActions
from .personalpiles import PersonalPileActions
from .roleteams import RolesTeams
from .interactions import PlayerInteractions
from .cardsvisibility import CardsVisibility
from .playerleaving import PlayerLeaving
from .specialactions import SpecialActions
from .flipping import FlippingCards

class Game(GameLog, FlippingCards, SpecialActions, PlayerLeaving, CardsVisibility, PlayerInteractions, RolesTeams, PersonalPileActions, GameScoringActions, GameUndoActions, ChipBankActions, GameTableActions):
    def __init__(
        self,
        num_players,
        deck_path,
        player_names=None,
        score_enabled=False,
        allow_reduce_score=False,
        enable_player_leaving=False,
        enable_player_return=False,
        enable_flipping=False, allow_flip_hand=False, allow_flip_table=False, allow_flip_player_cards=False,
        enable_special_actions=False,
        allow_insert_draw_deck=False,
        allow_insert_discard_pile=False,
        leave_conditions=None,
        enable_target_score=False,
        target_score=100,
        enable_score_warning=False,
        score_warning=80,
        require_point_confirmation=False,
        allow_take_from_table=False,
        allow_move_table_card_to_discard=False,
        allow_manual_table_cleanup=False,
        clear_table_on_round_end=False,
        allow_positioned_play=False,
        occupied_slot_action="invalid",
        enable_undo=False,
        allow_move_cards_on_table=False,
        allow_play_in_front_of_players=False,
        allow_draw_from_discard=False,
        draw_from_discard_mode="top",
        allow_face_down_table_cards=False,
        allow_move_table_sequences=False,
        allow_recycle_discard_to_deck=False,
        shared_discard_pile_count=1,
        personal_discard_pile_count=0,
        enable_chip_accounts=False,
        reset_chip_accounts_on_restart=True,
        minimum_bet=1,
        starting_balance=100,
        require_pot_withdrawal_confirmation=False,
        enable_table=True,
        enable_table_limits=False,
        limit_table_rows=True, limit_table_columns=True,
        max_table_rows=3, max_table_columns=5,
        enable_discard_pile=True,
        enable_personal_piles=False,
        personal_pile_count=1,
        personal_pile_settings=None,
        unequal_personal_piles=False,
        personal_pile_counts=None,
        enable_team_pile_access=False, enable_dealer_pile_access=False,
        enable_roles_teams=False,
        enable_dealer=False,
        enable_teams=False,
        team_count=1,
        team_names=None,
        player_teams=None,
        dealer_players=None,
        share_team_chips=False,
        share_team_score=False,
        enable_team_score=False,
        enable_interactions=False,
        interaction_options=None,
        enable_cards_visibility=False,
        cards_visibility=None,
        allow_choose_next_player=False,
        allow_reverse_turn_order=False,
        allow_skip_next_player=False,
        allow_play_multiple_cards=False,
        allow_discard_multiple_cards=False,
        allow_take_multiple_cards=False,
        allow_discard_multiple_table_cards=False,
        allow_shuffle_draw_deck=False,
        allow_draw_multiple_cards=False,
        allow_deal_cards=False,
        allow_shared_offer=False,
        enable_draw_pile_setup=False,
        draw_pile_setup=None,
        deal_starting_hands_from_piles=False,
        initial_hand_sources=None,
        enable_linked_recycling=False,
        draw_pile_recycling=None,
        allow_transfer_personal_piles=False,
        allow_take_whole_personal_pile=False,
        allow_discard_whole_personal_pile=False,
        enable_initial_personal_piles=False,
        initial_personal_piles=None,
        enable_initial_table_cards=False,
        initial_table_card_count=0,
        initial_table_source="main",
        enable_initial_discard_piles=False,
        initial_discard_piles=None,
        enable_individual_initial_hands=False,
        initial_hand_counts=None,
        starting_player_mode="first",
        starting_player_index=0,
        rotate_starting_player_on_restart=False,
        starting_player_extra_cards=0,
        allow_custom_score_changes=False,
        allow_hand_reordering=False,
        allow_peek_draw_pile=False,
        allow_search_draw_pile=False,
        allow_reorder_draw_peek=False,
        allow_bottom_draw_peek=False,
        allow_partial_pot_withdrawal=False,
        allow_split_pot=False,
        allow_new_deal=False,
        enable_initial_table_layout=False,
        initial_table_layout=None,
        enable_initial_table_sources=False,
        initial_table_sources=None,
        allow_transfer_personal_cards=False,
        allow_take_personal_cards=False,
        allow_discard_personal_cards=False,
        enable_end_turn_hand_limit=False,
        end_turn_hand_limit=7,
        enable_individual_hand_limits=False,
        individual_hand_limits=None,
        enable_turn_draw_limit=False,
        turn_draw_limit=1,
        enable_individual_draw_limits=False,
        individual_draw_limits=None,
        enable_turn_draw_minimum=False,
        turn_draw_minimum=1,
        waive_draw_minimum_when_empty=False,
        enable_individual_draw_minimums=False,
        individual_draw_minimums=None,
        allow_draw_to_hand_size=False,
        enable_turn_play_limit=False,
        turn_play_limit=1,
        enable_individual_play_limits=False,
        individual_play_limits=None,
        require_draw_minimum_before_play=False,
        block_draw_after_play=False,
        allow_deal_to_hand_size=False,
        allow_individual_deal_targets=False,
        allow_choose_deal_recipients=False,
        allow_individual_deal_counts=False,
        allow_reveal_to_table=False,
        allow_reveal_multiple_cards=False,
        allow_place_draw_face_down=False,
        allow_discard_draw_cards=False,
        allow_deal_draw_to_personal_pile=False,
        allow_transfer_draw_cards=False,
        allow_draw_from_bottom=False,
        allow_draw_random_cards=False,
        allow_return_table_cards=False,
        allow_peek_hidden_slot=False,
        allow_blind_swap=False,
        allow_disguised_swap=False,
        allow_insert_private_draw=False,
        allow_secret_archive=False,
        secret_role_setup=None,
        allow_return_personal_cards=False,
    ):
        if type(allow_peek_hidden_slot) is not bool:
            raise ValueError("allow_peek_hidden_slot must be true or false")
        self.allow_peek_hidden_slot = allow_peek_hidden_slot
        if type(allow_blind_swap) is not bool:
            raise ValueError("allow_blind_swap must be true or false")
        self.allow_blind_swap = allow_blind_swap
        if type(allow_disguised_swap) is not bool:
            raise ValueError("allow_disguised_swap must be true or false")
        self.allow_disguised_swap = allow_disguised_swap
        if type(allow_insert_private_draw) is not bool:
            raise ValueError("allow_insert_private_draw must be true or false")
        self.allow_insert_private_draw = allow_insert_private_draw
        if type(allow_secret_archive) is not bool:
            raise ValueError("allow_secret_archive must be true or false")
        self.allow_secret_archive = allow_secret_archive
        self.secret_archive = []
        self.card_states = {}
        self.reaction_turn = None
        self.reaction_queue = []
        self.group_round = None
        from .secretroles import normalize_secret_role_setup
        self.secret_role_setup = normalize_secret_role_setup(secret_role_setup, num_players)
        self.secret_role_assignments = []
        if not isinstance(allow_choose_next_player, bool):
            raise ValueError("allow_choose_next_player must be true or false")
        self.allow_choose_next_player = allow_choose_next_player
        if not isinstance(allow_reverse_turn_order, bool):
            raise ValueError("allow_reverse_turn_order must be true or false")
        self.allow_reverse_turn_order = allow_reverse_turn_order
        if not isinstance(allow_transfer_personal_piles, bool):
            raise ValueError("allow_transfer_personal_piles must be true or false")
        self.allow_transfer_personal_piles = allow_transfer_personal_piles
        if type(allow_transfer_personal_cards) is not bool:
            raise ValueError("allow_transfer_personal_cards must be true or false")
        self.allow_transfer_personal_cards = allow_transfer_personal_cards
        if type(allow_take_personal_cards) is not bool:
            raise ValueError("allow_take_personal_cards must be true or false")
        self.allow_take_personal_cards = allow_take_personal_cards
        if type(allow_discard_personal_cards) is not bool:
            raise ValueError("allow_discard_personal_cards must be true or false")
        self.allow_discard_personal_cards = allow_discard_personal_cards
        from .handlimit import validate_end_turn_hand_limit
        validate_end_turn_hand_limit(enable_end_turn_hand_limit, end_turn_hand_limit)
        self.enable_end_turn_hand_limit = enable_end_turn_hand_limit
        self.end_turn_hand_limit = end_turn_hand_limit
        from .turndrawlimit import validate_turn_draw_limit
        validate_turn_draw_limit(enable_turn_draw_limit, turn_draw_limit)
        self.enable_turn_draw_limit = enable_turn_draw_limit
        self.turn_draw_limit = turn_draw_limit
        from .turndrawlimit import validate_draw_after_play
        validate_draw_after_play(block_draw_after_play)
        self.block_draw_after_play = block_draw_after_play
        from .turnplaylimit import validate_turn_play_limit
        validate_turn_play_limit(enable_turn_play_limit, turn_play_limit)
        self.enable_turn_play_limit = enable_turn_play_limit
        self.turn_play_limit = turn_play_limit
        from .turnplaylimit import validate_draw_before_play
        validate_draw_before_play(require_draw_minimum_before_play)
        self.require_draw_minimum_before_play = require_draw_minimum_before_play
        from .turnplaylimit import normalize_individual_play_limits
        self.enable_individual_play_limits = enable_individual_play_limits
        self.individual_play_limits = normalize_individual_play_limits(enable_individual_play_limits,
            [] if individual_play_limits is None else individual_play_limits, num_players)
        self.enable_turn_draw_minimum = enable_turn_draw_minimum
        self.turn_draw_minimum = turn_draw_minimum
        from .turndrawminimum import validate_empty_draw_waiver
        validate_empty_draw_waiver(waive_draw_minimum_when_empty)
        self.waive_draw_minimum_when_empty = waive_draw_minimum_when_empty
        from .turndrawlimit import normalize_individual_draw_limits
        self.enable_individual_draw_limits = enable_individual_draw_limits
        self.individual_draw_limits = normalize_individual_draw_limits(enable_individual_draw_limits,
            [] if individual_draw_limits is None else individual_draw_limits, num_players)
        from .turndrawminimum import validate_draw_bounds, normalize_individual_draw_minimums
        self.enable_individual_draw_minimums = enable_individual_draw_minimums
        self.individual_draw_minimums = normalize_individual_draw_minimums(enable_individual_draw_minimums,
            [] if individual_draw_minimums is None else individual_draw_minimums, num_players)
        validate_draw_bounds(self.enable_turn_draw_minimum, self.turn_draw_minimum, self.enable_turn_draw_limit,
            self.turn_draw_limit, self.enable_individual_draw_limits, self.individual_draw_limits, num_players,
            self.enable_individual_draw_minimums, self.individual_draw_minimums)
        from .handlimit import normalize_individual_hand_limits
        self.enable_individual_hand_limits = enable_individual_hand_limits
        self.individual_hand_limits = normalize_individual_hand_limits(enable_individual_hand_limits,
            [] if individual_hand_limits is None else individual_hand_limits, num_players)
        if not isinstance(allow_take_whole_personal_pile, bool):
            raise ValueError("allow_take_whole_personal_pile must be true or false")
        self.allow_take_whole_personal_pile = allow_take_whole_personal_pile
        if not isinstance(allow_discard_whole_personal_pile, bool):
            raise ValueError("allow_discard_whole_personal_pile must be true or false")
        self.allow_discard_whole_personal_pile = allow_discard_whole_personal_pile
        self.pending_shared_offer = None
        self.pending_card_exchange = None
        self.turn_direction = 1
        if not isinstance(allow_skip_next_player, bool):
            raise ValueError("allow_skip_next_player must be true or false")
        self.allow_skip_next_player = allow_skip_next_player
        if not isinstance(allow_play_multiple_cards, bool):
            raise ValueError("allow_play_multiple_cards must be true or false")
        self.allow_play_multiple_cards = allow_play_multiple_cards
        if not isinstance(allow_discard_multiple_cards, bool):
            raise ValueError("allow_discard_multiple_cards must be true or false")
        self.allow_discard_multiple_cards = allow_discard_multiple_cards
        if not isinstance(allow_take_multiple_cards, bool):
            raise ValueError("allow_take_multiple_cards must be true or false")
        self.allow_take_multiple_cards = allow_take_multiple_cards
        if not isinstance(allow_discard_multiple_table_cards, bool):
            raise ValueError("allow_discard_multiple_table_cards must be true or false")
        self.allow_discard_multiple_table_cards = allow_discard_multiple_table_cards
        if not isinstance(num_players, int) or isinstance(num_players, bool) or num_players < 1:
            raise ValueError("num_players must be a positive integer")
        if player_names is not None and len(player_names) != num_players:
            raise ValueError("player_names must contain one name for each player")
        if not isinstance(minimum_bet, int) or isinstance(minimum_bet, bool) or minimum_bet < 1:
            raise ValueError("minimum_bet must be a positive integer")
        if not isinstance(starting_balance, int) or isinstance(starting_balance, bool) or starting_balance < 0:
            raise ValueError("starting_balance must be a non-negative integer")
        for label, value in (("shared_discard_pile_count", shared_discard_pile_count), ("personal_discard_pile_count", personal_discard_pile_count)):
            if not isinstance(value, int) or isinstance(value, bool) or not 0 <= value <= 20:
                raise ValueError(f"{label} must be an integer between 0 and 20")
        if shared_discard_pile_count == 0 and personal_discard_pile_count == 0:
            shared_discard_pile_count = 1
        self.enable_table = bool(enable_table)
        self.enable_discard_pile = bool(enable_discard_pile)
        self.players = [
            Player(player_names[i] if player_names is not None else f"Player{i+1}")
            for i in range(num_players)
        ]
        # Internal callers may supply the session's definition instead of a file.
        self.deck = (Deck.from_definition(
            deck_path.definition, path=deck_path.path
        ) if isinstance(deck_path, Deck) else Deck(deck_path))
        from .drawpiles import DrawPiles
        self.draw_piles = DrawPiles(self.deck.draw_pile, len(self.players))
        from .drawpilesetup import normalize_draw_pile_setup
        if not isinstance(enable_draw_pile_setup, bool):
            raise ValueError("enable_draw_pile_setup must be true or false")
        self.enable_draw_pile_setup = enable_draw_pile_setup
        self.draw_pile_setup = normalize_draw_pile_setup([] if draw_pile_setup is None else draw_pile_setup, len(self.players))
        from .drawpilesetup import normalize_hand_sources
        self.deal_starting_hands_from_piles = deal_starting_hands_from_piles
        self.initial_hand_sources = normalize_hand_sources(deal_starting_hands_from_piles, [] if initial_hand_sources is None else initial_hand_sources, len(self.players))
        from .initialhands import normalize_initial_hand_counts
        self.enable_individual_initial_hands = enable_individual_initial_hands
        self.initial_hand_counts = normalize_initial_hand_counts(
            enable_individual_initial_hands, [] if initial_hand_counts is None else initial_hand_counts, len(self.players))
        from .drawrecycling import normalize_recycling
        if type(enable_linked_recycling) is not bool:
            raise ValueError("enable_linked_recycling must be true or false")
        self.enable_linked_recycling = enable_linked_recycling
        self.draw_pile_recycling = normalize_recycling({} if draw_pile_recycling is None else draw_pile_recycling, self.draw_pile_setup, shared_discard_pile_count, personal_discard_pile_count)
        self.shared_discard_pile_count = shared_discard_pile_count
        self.personal_discard_pile_count = personal_discard_pile_count
        self.discard_piles = [[] for _ in range(shared_discard_pile_count)]
        from .initialdiscards import normalize_initial_discards
        self.enable_initial_discard_piles = enable_initial_discard_piles
        self.initial_discard_piles = normalize_initial_discards(
            enable_initial_discard_piles, [] if initial_discard_piles is None else initial_discard_piles,
            shared_discard_pile_count)
        self.personal_discard_piles = [
            [[] for _ in range(personal_discard_pile_count)] for _ in self.players
        ]
        self.table_cards = []
        from .startingplayer import validate_starting_player
        validate_starting_player(starting_player_mode, starting_player_index, len(self.players))
        from .startingplayer import validate_starter_rotation
        validate_starter_rotation(rotate_starting_player_on_restart)
        self.rotate_starting_player_on_restart = rotate_starting_player_on_restart
        from .initialhands import validate_starter_extra_cards
        validate_starter_extra_cards(starting_player_extra_cards)
        self.starting_player_extra_cards = starting_player_extra_cards
        self.starting_player_mode = starting_player_mode
        self.starting_player_index = starting_player_index
        self.round_start_player_index = 0
        self.current_player_index = 0
        self.history = []
        self.game_log = []
        self.enable_undo = bool(enable_undo)
        self.allow_move_cards_on_table = bool(allow_move_cards_on_table or allow_move_table_sequences)
        self.allow_play_in_front_of_players = bool(allow_play_in_front_of_players)
        self.allow_draw_from_discard = bool(allow_draw_from_discard)
        self.draw_from_discard_mode = (
            draw_from_discard_mode if draw_from_discard_mode in {"top", "any"} else "top"
        )
        self.allow_face_down_table_cards = bool(allow_face_down_table_cards)
        self.allow_move_table_sequences = bool(allow_move_table_sequences)
        self.allow_recycle_discard_to_deck = bool(allow_recycle_discard_to_deck)
        self.reset_chip_accounts_on_restart = bool(reset_chip_accounts_on_restart)
        self.enable_chip_accounts = bool(enable_chip_accounts)
        if type(allow_partial_pot_withdrawal) is not bool:
            raise ValueError("allow_partial_pot_withdrawal must be true or false")
        self.allow_partial_pot_withdrawal = allow_partial_pot_withdrawal
        if type(allow_split_pot) is not bool:
            raise ValueError("allow_split_pot must be true or false")
        self.allow_split_pot = allow_split_pot
        if type(allow_new_deal) is not bool:
            raise ValueError("allow_new_deal must be true or false")
        self.allow_new_deal = allow_new_deal
        self.minimum_bet = minimum_bet
        self.starting_balance = starting_balance
        self.require_pot_withdrawal_confirmation = bool(require_pot_withdrawal_confirmation)
        self.chip_balances = [starting_balance if enable_chip_accounts else 0 for _ in self.players]
        self.chip_pot = 0
        self.pending_pot_withdrawal = None
        self.undo_stack = []
        self.cards_drawn_this_turn = 0
        self.discard_draws_this_turn = 0
        self.cards_played_this_turn = 0
        self.cards_per_player = 0
        self.score_enabled = score_enabled
        if type(allow_custom_score_changes) is not bool:
            raise ValueError("allow_custom_score_changes must be true or false")
        self.allow_custom_score_changes = allow_custom_score_changes
        if type(allow_hand_reordering) is not bool:
            raise ValueError("allow_hand_reordering must be true or false")
        self.allow_hand_reordering = allow_hand_reordering
        if type(allow_peek_draw_pile) is not bool:
            raise ValueError("allow_peek_draw_pile must be true or false")
        self.allow_peek_draw_pile = allow_peek_draw_pile
        if type(allow_search_draw_pile) is not bool:
            raise ValueError("allow_search_draw_pile must be true or false")
        self.allow_search_draw_pile = allow_search_draw_pile
        if type(allow_reorder_draw_peek) is not bool:
            raise ValueError("allow_reorder_draw_peek must be true or false")
        self.allow_reorder_draw_peek = allow_reorder_draw_peek
        if type(allow_bottom_draw_peek) is not bool:
            raise ValueError("allow_bottom_draw_peek must be true or false")
        self.allow_bottom_draw_peek = allow_bottom_draw_peek
        self.allow_reduce_score = bool(allow_reduce_score)
        self.require_point_confirmation = require_point_confirmation and score_enabled
        self.scores = [0 for _ in self.players]
        self.pending_point_request = None
        self.allow_take_from_table = allow_take_from_table
        self.allow_move_table_card_to_discard = allow_move_table_card_to_discard
        self.allow_manual_table_cleanup = allow_manual_table_cleanup
        self.clear_table_on_round_end = clear_table_on_round_end
        self.allow_positioned_play = bool(allow_positioned_play or allow_face_down_table_cards or allow_move_table_sequences)
        self.occupied_slot_action = (
            occupied_slot_action if occupied_slot_action in {"invalid", "swap"} else "invalid"
        )

        self.initialize_personal_piles(enable_personal_piles, personal_pile_count, personal_pile_settings,
                                       unequal_personal_piles, personal_pile_counts, enable_team_pile_access, enable_dealer_pile_access)
        from .initialpersonalpiles import normalize_initial_personal_piles
        self.enable_initial_personal_piles = enable_initial_personal_piles
        self.initial_personal_piles = normalize_initial_personal_piles(
            enable_initial_personal_piles, [] if initial_personal_piles is None else initial_personal_piles,
            self.personal_pile_counts)
        self.initialize_roles_teams(enable_roles_teams, enable_dealer, enable_teams, team_count, team_names, player_teams, dealer_players)
        self.initialize_table_limits(enable_table_limits, max_table_rows, max_table_columns, limit_table_rows, limit_table_columns)
        if self.enable_table and self.enable_table_limits:
            self.allow_positioned_play = True
        from .initialtable import validate_initial_table
        validate_initial_table(enable_initial_table_cards, initial_table_card_count, initial_table_source)
        self.enable_initial_table_cards = enable_initial_table_cards
        self.initial_table_card_count = initial_table_card_count
        self.initial_table_source = initial_table_source
        from .initialtable import normalize_initial_table_sources
        self.enable_initial_table_sources = enable_initial_table_sources
        self.initial_table_sources = normalize_initial_table_sources(enable_initial_table_sources,
            [] if initial_table_sources is None else initial_table_sources, initial_table_card_count)
        from .initialtable import normalize_initial_table_layout
        self.enable_initial_table_layout = enable_initial_table_layout
        self.initial_table_layout = normalize_initial_table_layout(enable_initial_table_layout,
            [] if initial_table_layout is None else initial_table_layout, initial_table_card_count)
        self.initialize_flipping(enable_flipping, allow_flip_hand, allow_flip_table, allow_flip_player_cards)
        self.initialize_special_actions(enable_special_actions, allow_insert_draw_deck, allow_insert_discard_pile, allow_shuffle_draw_deck, allow_draw_multiple_cards, allow_deal_cards, allow_shared_offer)
        if type(allow_draw_to_hand_size) is not bool:
            raise ValueError("allow_draw_to_hand_size must be true or false")
        self.allow_draw_to_hand_size = allow_draw_to_hand_size
        if type(allow_deal_to_hand_size) is not bool:
            raise ValueError("allow_deal_to_hand_size must be true or false")
        self.allow_deal_to_hand_size = allow_deal_to_hand_size
        if type(allow_individual_deal_targets) is not bool:
            raise ValueError("allow_individual_deal_targets must be true or false")
        self.allow_individual_deal_targets = allow_individual_deal_targets
        if type(allow_choose_deal_recipients) is not bool:
            raise ValueError("allow_choose_deal_recipients must be true or false")
        self.allow_choose_deal_recipients = allow_choose_deal_recipients
        if type(allow_individual_deal_counts) is not bool:
            raise ValueError("allow_individual_deal_counts must be true or false")
        self.allow_individual_deal_counts = allow_individual_deal_counts
        if type(allow_reveal_to_table) is not bool:
            raise ValueError("allow_reveal_to_table must be true or false")
        self.allow_reveal_to_table = allow_reveal_to_table
        if type(allow_reveal_multiple_cards) is not bool:
            raise ValueError("allow_reveal_multiple_cards must be true or false")
        self.allow_reveal_multiple_cards = allow_reveal_multiple_cards
        if type(allow_place_draw_face_down) is not bool:
            raise ValueError("allow_place_draw_face_down must be true or false")
        self.allow_place_draw_face_down = allow_place_draw_face_down
        if type(allow_discard_draw_cards) is not bool:
            raise ValueError("allow_discard_draw_cards must be true or false")
        self.allow_discard_draw_cards = allow_discard_draw_cards
        if type(allow_deal_draw_to_personal_pile) is not bool:
            raise ValueError("allow_deal_draw_to_personal_pile must be true or false")
        self.allow_deal_draw_to_personal_pile = allow_deal_draw_to_personal_pile
        if type(allow_transfer_draw_cards) is not bool:
            raise ValueError("allow_transfer_draw_cards must be true or false")
        self.allow_transfer_draw_cards = allow_transfer_draw_cards
        if type(allow_draw_from_bottom) is not bool:
            raise ValueError("allow_draw_from_bottom must be true or false")
        self.allow_draw_from_bottom = allow_draw_from_bottom
        if type(allow_draw_random_cards) is not bool:
            raise ValueError("allow_draw_random_cards must be true or false")
        self.allow_draw_random_cards = allow_draw_random_cards
        if type(allow_return_table_cards) is not bool:
            raise ValueError("allow_return_table_cards must be true or false")
        self.allow_return_table_cards = allow_return_table_cards
        if type(allow_return_personal_cards) is not bool:
            raise ValueError("allow_return_personal_cards must be true or false")
        self.allow_return_personal_cards = allow_return_personal_cards
        self.initialize_leaving(enable_player_leaving, leave_conditions, enable_player_return)
        self.initialize_score_limits(enable_target_score, target_score, enable_score_warning, score_warning)
        self.configuration_info = {"name": "Unknown", "modified": None}
        self.initialize_cards_visibility(enable_cards_visibility, cards_visibility)
        self.initialize_interactions(enable_interactions, interaction_options)
        self.initialize_team_resources(share_team_chips, share_team_score, enable_team_score, pool=True)
        self.apply_feature_settings()

    def apply_feature_settings(self):
        if not self.enable_flipping:
            self.allow_face_down_table_cards = False
        if not self.enable_table:
            for option in ("allow_take_from_table", "allow_move_table_card_to_discard",
                           "allow_manual_table_cleanup", "clear_table_on_round_end",
                           "allow_positioned_play", "allow_move_cards_on_table",
                           "allow_play_in_front_of_players", "allow_face_down_table_cards",
                           "allow_move_table_sequences"):
                setattr(self, option, False)
        if not self.enable_discard_pile:
            for option in ("allow_draw_from_discard", "allow_recycle_discard_to_deck",
                           "allow_move_table_card_to_discard", "allow_manual_table_cleanup",
                           "clear_table_on_round_end"):
                setattr(self, option, False)

    @property
    def session(self):
        from .session import SessionController
        if not hasattr(self, "_session_controller"):
            self._session_controller = SessionController(self)
        return self._session_controller

    def start(self, cards_per_player=5, *, starting_player_override=None):
        if not isinstance(cards_per_player, int) or isinstance(cards_per_player, bool) or cards_per_player < 0:
            raise ValueError("cards_per_player must be a non-negative integer")

        from .startingplayer import validate_starting_player
        validate_starting_player(self.starting_player_mode, self.starting_player_index, len(self.players))
        if starting_player_override is not None:
            validate_starting_player("chosen", starting_player_override, len(self.players))
        if self.enable_draw_pile_setup:
            from .drawpilesetup import normalize_draw_pile_setup
            self.draw_pile_setup = normalize_draw_pile_setup(self.draw_pile_setup, len(self.players))
            if any(entry["id"] in {pile.id for pile in self.draw_piles.view()} for entry in self.draw_pile_setup):
                raise ValueError("Initial draw pile IDs already exist in this session.")
        from .drawpilesetup import starting_card_requirement
        required_cards = starting_card_requirement(self, cards_per_player, starting_player=starting_player_override)
        available_cards = len(self.deck.flat_deck)
        if required_cards > available_cards:
            if self.enable_draw_pile_setup or self.enable_initial_personal_piles or self.enable_initial_table_cards or self.enable_initial_discard_piles or self.enable_individual_initial_hands or self.starting_player_extra_cards:
                raise ValueError(f"Starting hands and configured piles require {required_cards} cards; the deck has {available_cards}.")
            raise ValueError(
                f"Cannot deal {cards_per_player} cards to {len(self.players)} players: "
                f"the deck has {available_cards} cards, but {required_cards} are required."
            )

        self.card_states = {}
        self.reaction_turn = None
        self.reaction_queue = []
        self.secret_archive.clear()
        self.group_round = None
        self.cards_per_player = cards_per_player
        self.deck.shuffle()
        from .drawpilesetup import populate_draw_piles
        if self.deal_starting_hands_from_piles:
            populate_draw_piles(self)
        from .startingplayer import select_starting_player
        starting_player = select_starting_player(self, starting_player_override) if self.starting_player_extra_cards else None
        from .initialhands import initial_hand_sizes
        hand_sizes = initial_hand_sizes(self, cards_per_player, starting_player)
        for round_index in range(max(hand_sizes, default=0)):
            for index, player in enumerate(self.players):
                if round_index >= hand_sizes[index]:
                    continue
                source = self.initial_hand_sources[index] if self.deal_starting_hands_from_piles else "main"
                player.draw_card(self.draw_piles.get(source).draw_card())
        if not self.deal_starting_hands_from_piles:
            populate_draw_piles(self)
        from .initialpersonalpiles import populate_personal_piles
        populate_personal_piles(self)
        from .initialtable import populate_initial_table
        populate_initial_table(self)
        from .initialdiscards import populate_initial_discards
        populate_initial_discards(self)
        self.current_player_index = (starting_player if starting_player is not None
                                     else select_starting_player(self, starting_player_override))
        self.round_start_player_index = self.current_player_index
        from .secretroles import deal_secret_roles
        deal_secret_roles(self)
        self.ensure_initial_log()

    def restart(self, keep_scores=False):
        """Create a fresh game with the same setup, optionally retaining scores."""
        from .gamecreation import restart_game
        return restart_game(self, keep_scores=keep_scores)

    def log_draws_for_turn(self):
        if self.cards_drawn_this_turn > 0:
            player_name = self.players[self.current_player_index].name
            entry = {"player": player_name, "action": "draw_multiple", "count": self.cards_drawn_this_turn}
            self.record_event(entry)
            self.cards_drawn_this_turn = 0
        self.discard_draws_this_turn = 0

    def move_hand_card(self, source, target):
        from .handordering import move_hand_card
        return move_hand_card(self, source, target)

    def deal_card_to_current(self, draw_pile_id="main"):
        from .drawpiles import resolve_draw_pile
        pile = resolve_draw_pile(self, draw_pile_id)
        from .turndrawlimit import turn_draw_limit_error
        error = turn_draw_limit_error(self)
        if error:
            raise error
        if not pile.cards:
            from .drawrecycling import draw_capacity
            if draw_capacity(self, draw_pile_id):
                self.recycle_discard_into_deck(draw_pile_id)
        card = (self.deck if draw_pile_id == "main" else pile).draw_card()
        player = self.players[self.current_player_index]
        if card:
            player.draw_card(card)
            self.cards_drawn_this_turn += 1
            self.log_action(player.name, "draw_card", draw_pile_id=draw_pile_id)
        return card

    @property
    def discard_pile(self):
        """Backward-compatible alias for the first shared discard pile."""
        return self.discard_piles[0] if self.discard_piles else []

    @discard_pile.setter
    def discard_pile(self, cards):
        if not hasattr(self, "discard_piles") or not self.discard_piles:
            self.discard_piles = [cards]
        else:
            self.discard_piles[0] = cards

    def ensure_discard_pile_state(self):
        """Normalize legacy fields explicitly at load/restore boundaries."""
        personal_count = getattr(self, "personal_discard_pile_count", 0)
        if not isinstance(personal_count, int) or isinstance(personal_count, bool) or personal_count < 0:
            personal_count = 0
        self.personal_discard_pile_count = personal_count
        shared = getattr(self, "discard_piles", None)
        if not isinstance(shared, list) or (not shared and not personal_count):
            legacy_pile = self.__dict__.get("discard_pile", [])
            if not isinstance(legacy_pile, list):
                legacy_pile = []
            shared = [legacy_pile]
            self.discard_piles = shared
        self.shared_discard_pile_count = len(shared)

        personal = getattr(self, "personal_discard_piles", None)
        if not isinstance(personal, list):
            personal = []
        personal = [
            (list(piles) if isinstance(piles, list) else [])[:personal_count]
            for piles in personal[:len(self.players)]
        ]
        while len(personal) < len(self.players):
            personal.append([])
        for piles in personal:
            piles.extend([] for _ in range(personal_count - len(piles)))
        self.personal_discard_piles = personal

    def all_discard_piles(self):
        """Enumerate normalized piles without changing state or list identities."""
        piles = [(f"Shared discard {index + 1}", pile) for index, pile in enumerate(self.discard_piles)]
        for player_index, player_piles in enumerate(self.personal_discard_piles):
            name = self.players[player_index].name
            piles.extend((f"{name}'s discard {index + 1}", pile) for index, pile in enumerate(player_piles))
        return piles

    def play_back_to_draw_pile(self, index, draw_pile_id="main"):
        """Play publicly and shuffle back when both destination areas are disabled."""
        if self.enable_table or self.enable_discard_pile or self.enable_interactions:
            return None
        from .drawpiles import resolve_draw_pile
        pile = resolve_draw_pile(self, draw_pile_id)
        from .turnplaylimit import require_turn_plays
        require_turn_plays(self)
        player = self.players[self.current_player_index]
        card = player.play_card(index)
        if card is None:
            return None
        self.cards_played_this_turn += 1
        pile.cards.append(card)
        (self.deck if draw_pile_id == "main" else pile).shuffle()
        self.log_action(player.name, "play_back_to_draw_pile", card, draw_pile_id=draw_pile_id)
        return card

    def discard_from_current(self, index, pile_index=0, personal=False):
        from .discardvalidation import discard_destination
        destination = discard_destination(self, pile_index, personal)
        if destination is None:
            return None
        player = self.players[self.current_player_index]
        card = player.play_card(index)

        if card:
            destination.append(card)
            name = f"{player.name}'s discard {pile_index + 1}" if personal else f"Shared discard {pile_index + 1}"
            self.log_action(player.name, "discard", card, destination=name)
            return card   # ✅ success
        else:
            return None   # ❌ failure

    def finish_turn(self, next_player=None, skip_next=False):
        """End a turn and report whether it ended the round and cleared the table."""
        if self.reaction_turn is not None or skip_next or type(skip_next) is not bool:
            from .actionerrors import ActionValidationError
            available = self.session.end_turn_availability(next_player, skip_next=skip_next)
            if not available.allowed:
                raise ActionValidationError(available.code, available.reason)
        if next_player is not None:
            from .turnorder import next_player_error
            error = next_player_error(self, next_player)
            if error:
                raise error
            if self.current_player_must_confirm_point() or self.current_player_must_confirm_pot_withdrawal():
                from .actionerrors import ActionValidationError
                raise ActionValidationError("confirmation_required", "Complete the pending confirmation first.")
        from .handlimit import end_turn_hand_limit_error
        error = end_turn_hand_limit_error(self)
        if error:
            raise error
        from .turndrawminimum import end_turn_draw_minimum_error
        error = end_turn_draw_minimum_error(self)
        if error:
            raise error
        self.log_draws_for_turn()
        self.cards_played_this_turn = 0
        active = self.active_player_indices()
        if not active:
            self.log_action("", "all_players_left")
            return True, 0
        if self.turn_direction == 1:
            automatic = next((i for i in active if i > self.current_player_index), active[0])
        else:
            automatic = next((i for i in reversed(active) if i < self.current_player_index), active[-1])
        following = next_player if next_player is not None else automatic
        from .startingplayer import crosses_round_boundary
        round_ended = next_player is None and crosses_round_boundary(self, self.current_player_index, following)
        if skip_next:
            skipped = automatic
            ordered = active if self.turn_direction == 1 else list(reversed(active))
            following = ordered[(ordered.index(skipped) + 1) % len(ordered)]
            round_ended = round_ended or crosses_round_boundary(self, skipped, following)
            self.log_action(self.players[self.current_player_index].name, "player_skipped",
                            target=self.players[skipped].name)
        if next_player is not None:
            self.log_action(self.players[self.current_player_index].name, "turn_passed",
                            target=self.players[following].name)
        cleared_count = 0
        if round_ended:
            self.log_action("", "round_ended")
        if round_ended and self.clear_table_on_round_end:
            cleared_count = self.clear_table(automatic=True)
        self.current_player_index = following
        self.log_action(self.players[following].name, "turn_started")
        return round_ended, cleared_count

    def reverse_turn_order(self):
        from .actionavailability import action_availability
        from .actionerrors import ActionValidationError
        available = action_availability(self, "reverse_turn_order")
        if not available.allowed:
            raise ActionValidationError(available.code, available.reason)
        self.turn_direction *= -1
        self.log_action(self.players[self.current_player_index].name, "turn_direction_changed",
                        direction="forward" if self.turn_direction == 1 else "reverse")
        return self.turn_direction
