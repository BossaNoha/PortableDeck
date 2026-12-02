"""Game options panel for the settings window."""
import tkinter as tk
from ..ui.tooltip import add_tooltip
from ..ui.collapsiblesection import CollapsibleSection
from ..ui.responsivesections import ResponsiveSections
from .personalpilesettings import PersonalPileSettings
from .rolesteamssettings import RolesTeamsSettings
from .interactionsettings import InteractionSettings
from .cardsvisibilitysettings import CardsVisibilitySettings
from .scorelimitssettings import ScoreLimitsSettings
from .playerleavingsettings import PlayerLeavingSettings
from .specialactionssettings import SpecialActionsSettings
from .flippingsettings import FlippingSettings
from .drawpilesettings import DrawPileSettings
from .initialtablesettings import InitialTableSettings
from .initialdiscardsettings import InitialDiscardSettings
from .initialhandsettings import InitialHandSettings
from .startingplayersettings import StartingPlayerSettings
from .individualhandlimitsettings import IndividualHandLimitSettings
from .individualdrawlimitsettings import IndividualDrawLimitSettings
from .individualplaylimitsettings import IndividualPlayLimitSettings
from .individualdrawminimumsettings import IndividualDrawMinimumSettings


class GameSettingsPanel:
    def __init__(self, parent, root, settings, fit_window, players_var=None, player_name=None, custom_names_var=None, color_categories_var=None, starting_hand_var=None):
        self.starting_hand_var = starting_hand_var if starting_hand_var is not None else tk.StringVar(value=str(settings.get("cards_per_player", 5)))
        self.color_categories_var = color_categories_var if color_categories_var is not None else tk.BooleanVar(value=settings.get("color_game_settings_categories", False))
        self.custom_names_var = custom_names_var if custom_names_var is not None else tk.BooleanVar(value=settings.get("use_custom_player_names", False))
        self.split_pot_var = tk.BooleanVar(value=settings.get("allow_split_pot", False))
        self.partial_pot_var = tk.BooleanVar(value=settings.get("allow_partial_pot_withdrawal", False))
        self.reset_chips_var = tk.BooleanVar(value=settings.get("reset_chip_accounts_on_restart", True))
        self.shared_chips_var = tk.BooleanVar(value=settings.get("share_team_chips", False))
        self.hand_reordering_var = tk.BooleanVar(value=settings.get("allow_hand_reordering", False))
        self.reduce_score_var = tk.BooleanVar(value=settings.get("allow_reduce_score", False))
        self.custom_score_var = tk.BooleanVar(value=settings.get("allow_custom_score_changes", False))
        self.shared_score_var = tk.BooleanVar(value=settings.get("share_team_score", False))
        self.team_score_var = tk.BooleanVar(value=settings.get("enable_team_score", False))
        self.player_name = player_name
        self.settings = settings
        self.discard_multiple_var = tk.BooleanVar(value=settings.get("allow_discard_multiple_cards", False))
        self.discard_multiple_table_var = tk.BooleanVar(value=settings.get("allow_discard_multiple_table_cards", False))
        self.take_multiple_var = tk.BooleanVar(value=settings.get("allow_take_multiple_cards", False))
        self.play_multiple_var = tk.BooleanVar(value=settings.get("allow_play_multiple_cards", False))
        self.skip_next_player_var = tk.BooleanVar(value=settings.get("allow_skip_next_player", False))
        self.reverse_turn_order_var = tk.BooleanVar(value=settings.get("allow_reverse_turn_order", False))
        self.empty_draw_waiver_var = tk.BooleanVar(value=settings.get("waive_draw_minimum_when_empty", False))
        self.block_draw_after_play_var = tk.BooleanVar(value=settings.get("block_draw_after_play", False))
        self.draw_before_play_var = tk.BooleanVar(value=settings.get("require_draw_minimum_before_play", False))
        self.draw_minimum_var = tk.BooleanVar(value=settings.get("enable_turn_draw_minimum", False))
        self.draw_minimum_count_var = tk.StringVar(value=str(settings.get("turn_draw_minimum", 1)))
        self.play_limit_var = tk.BooleanVar(value=settings.get("enable_turn_play_limit", False))
        self.play_limit_count_var = tk.StringVar(value=str(settings.get("turn_play_limit", 1)))
        self.draw_limit_var = tk.BooleanVar(value=settings.get("enable_turn_draw_limit", False))
        self.draw_limit_count_var = tk.StringVar(value=str(settings.get("turn_draw_limit", 1)))
        self.hand_limit_var = tk.BooleanVar(value=settings.get("enable_end_turn_hand_limit", False))
        self.hand_limit_count_var = tk.StringVar(value=str(settings.get("end_turn_hand_limit", 7)))
        self.choose_next_player_var = tk.BooleanVar(value=settings.get("allow_choose_next_player", False))
        self.players_var = players_var or tk.StringVar(value=str(settings.get("num_players", 3)))
        self.table_limits_var = tk.BooleanVar(value=settings.get("enable_table_limits", False))
        self.limit_rows_var = tk.BooleanVar(value=settings.get("limit_table_rows", True))
        self.limit_columns_var = tk.BooleanVar(value=settings.get("limit_table_columns", True))
        self.table_rows_var = tk.StringVar(value=str(settings.get("max_table_rows", 3)))
        self.table_columns_var = tk.StringVar(value=str(settings.get("max_table_columns", 5)))
        self.table_enabled_var = tk.BooleanVar(value=settings.get("enable_table", True))
        self.discard_enabled_var = tk.BooleanVar(value=settings.get("enable_discard_pile", True))
        self.save_discard_var = tk.BooleanVar(value=settings.get("save_discard_on_exit", True))
        self.root = root
        self.fit_window = fit_window
        self.score_var = tk.BooleanVar(value=bool(settings.get("enable_score_counter", False)))
        self.confirmation_var = tk.BooleanVar(
            value=bool(settings.get("require_point_confirmation", False))
        )
        self.take_table_var = tk.BooleanVar(value=bool(settings.get("allow_take_from_table", False)))
        self.table_to_discard_var = tk.BooleanVar(
            value=bool(settings.get("allow_move_table_card_to_discard", False))
        )
        self.manual_cleanup_var = tk.BooleanVar(
            value=bool(settings.get("allow_manual_table_cleanup", False))
        )
        self.round_cleanup_var = tk.BooleanVar(
            value=bool(settings.get("clear_table_on_round_end", False))
        )
        self.positioned_play_var = tk.BooleanVar(
            value=bool(settings.get("allow_positioned_play", False))
        )
        self.move_table_cards_var = tk.BooleanVar(
            value=bool(settings.get("allow_move_cards_on_table", False))
        )
        self.play_in_front_var = tk.BooleanVar(
            value=bool(settings.get("allow_play_in_front_of_players", False))
        )
        self.draw_from_discard_var = tk.BooleanVar(
            value=bool(settings.get("allow_draw_from_discard", False))
        )
        mode = settings.get("draw_from_discard_mode", "top")
        self.discard_draw_mode_var = tk.StringVar(
            value="Take any card" if mode == "any" else "Take only the top card"
        )
        self.chip_accounts_var = tk.BooleanVar(
            value=bool(settings.get("enable_chip_accounts", False))
        )
        self.minimum_bet_var = tk.StringVar(value=str(settings.get("minimum_bet", 1)))
        self.starting_balance_var = tk.StringVar(value=str(settings.get("starting_balance", 100)))
        self.pot_confirmation_var = tk.BooleanVar(
            value=bool(settings.get("require_pot_withdrawal_confirmation", False))
        )
        self.occupied_slot_action_var = tk.StringVar(
            value=settings.get("occupied_slot_action", "invalid")
        )
        self.face_down_var = tk.BooleanVar(value=bool(settings.get("allow_face_down_table_cards", False)))
        self.move_sequences_var = tk.BooleanVar(value=bool(settings.get("allow_move_table_sequences", False)))
        self.recycle_discard_var = tk.BooleanVar(value=bool(settings.get("allow_recycle_discard_to_deck", False)))
        self.personal_discard_count_var = tk.StringVar(value=str(settings.get("personal_discard_pile_count", 0)))
        self.shared_discard_count_var = tk.StringVar(value=str(settings.get("shared_discard_pile_count", 1)))
        self.expanded_var = tk.BooleanVar(value=False)

        self.button = add_tooltip(
            tk.Button(parent, text="Game Settings ▸", command=self.toggle),
            "Expand optional scoring, table, discard pile, and chip-account settings.",
        )
        self.button.grid(row=7, column=0, columnspan=3, sticky="w", pady=(8, 2))
        self.frame = tk.LabelFrame(parent, text="Game Settings", padx=8, pady=5)
        self.frame.grid(row=8, column=0, columnspan=3, sticky="ew", pady=4)
        self.frame.grid_remove()
        self._build_controls()

    def _build_controls(self):
        self.category_layout = ResponsiveSections(self.frame)
        self.category_layout.grid(row=0, column=0, sticky="ew")
        self.frame.columnconfigure(0, weight=1)
        self.sections = self.category_layout.sections

        def section(title):
            panel = CollapsibleSection(self.category_layout, title, self.category_changed)
            self.category_layout.add(panel)
            return panel.content

        self.initial_hands = InitialHandSettings(section("Starting hands"), self.settings, self.players_var,
                                                 self.starting_hand_var, self.category_changed, self.player_name)

        hand = section("Hand")
        tk.Checkbutton(hand, text="Allow rearranging cards in hand", variable=self.hand_reordering_var,
                       wraplength=280, justify="left").pack(anchor="w")

        scoring = section("Scoring")
        add_tooltip(tk.Checkbutton(
            scoring,
            text="Enable score counters and point requests",
            variable=self.score_var,
        ), "Show each player's score and allow point requests.").pack(anchor="w")
        self.confirmation_check = tk.Checkbutton(
            scoring,
            text="Require approval from the other players for a point",
            variable=self.confirmation_var,
        )
        add_tooltip(self.confirmation_check, "Other players must approve a point request before it is awarded.").pack(anchor="w")

        self.reduce_score_check = tk.Checkbutton(scoring, text="Enable Reduce score", variable=self.reduce_score_var)
        self.reduce_score_check.pack(anchor="w")
        self.custom_score_check = tk.Checkbutton(scoring, text="Allow custom score changes", variable=self.custom_score_var)
        self.custom_score_check.pack(anchor="w")
        self.shared_score_check = tk.Checkbutton(scoring, text="Shared score within team", variable=self.shared_score_var)
        self.shared_score_check.pack(anchor="w")
        self.team_score_check = tk.Checkbutton(scoring, text="Score for team", variable=self.team_score_var)
        self.team_score_check.pack(anchor="w")
        self.score_limits = ScoreLimitsSettings(scoring, self.settings, self.score_var)
        chips = section("Chip accounts")

        discard_section = section("Discard pile")
        tk.Checkbutton(discard_section, text="Enable discard pile", variable=self.discard_enabled_var,
                       command=self.update_feature_controls).pack(anchor="w")
        self.discard_options = tk.Frame(discard_section)
        self.discard_options.pack(fill="x")
        discard_pile = self.discard_options
        add_tooltip(tk.Checkbutton(discard_pile, text="Allow discarding multiple hand cards at once",
                                  variable=self.discard_multiple_var, wraplength=280, justify="left"),
                    "Choose multiple hand cards and one shared or personal discard pile. "
                    "Cards are discarded in hand order as one action.").pack(anchor="w")
        add_tooltip(tk.Checkbutton(
            discard_pile,
            text="Save discard pile when the game window closes",
            variable=self.save_discard_var,
            wraplength=280, justify="left", anchor="w",
        ), "Save the discard pile to the app's internal data when exiting the app.").pack(anchor="w")
        draw_toggle = tk.Checkbutton(
            discard_pile,
            text="Allow drawing from the discard pile",
            variable=self.draw_from_discard_var,
            command=self.update_discard_draw_controls,
        )
        add_tooltip(draw_toggle, "Add an action that takes a card from the discard pile into the current hand.").pack(anchor="w")
        self.discard_draw_mode_menu = tk.OptionMenu(
            discard_pile, self.discard_draw_mode_var,
            "Take only the top card", "Take any card",
        )
        self.discard_draw_mode_menu.pack(anchor="w", padx=(20, 0))

        table_section = section("Table")
        tk.Checkbutton(table_section, text="Enable table", variable=self.table_enabled_var,
                       command=self.update_feature_controls).pack(anchor="w")
        self.table_options = tk.Frame(table_section)
        self.table_options.pack(fill="x")
        self.table_settings_section = CollapsibleSection(self.table_options, "Table settings", self.category_changed)
        self.table_settings_section.pack(fill="x", pady=(4, 0))
        self.table_actions_section = CollapsibleSection(self.table_options, "Table actions", self.category_changed)
        self.table_actions_section.pack(fill="x", pady=(4, 0))
        table = self.table_settings_section.content
        self.initial_table = InitialTableSettings(table, self.settings, self.category_changed)
        tk.Checkbutton(table, text="Limit table rows and columns", variable=self.table_limits_var,
                       command=self.update_feature_controls).pack(anchor="w")
        self.table_dimensions = tk.Frame(table)
        self.table_dimensions.pack(anchor="w", padx=18, pady=(0, 5))
        self.dimension_inputs = []
        for row, (label, variable, enabled) in enumerate((("Maximum rows:", self.table_rows_var, self.limit_rows_var),
                                                        ("Maximum columns:", self.table_columns_var, self.limit_columns_var))):
            tk.Checkbutton(self.table_dimensions, text=label, variable=enabled,
                           command=self.update_feature_controls).grid(row=row, column=0, sticky="w")
            entry = tk.Spinbox(self.table_dimensions, from_=1, to=20, width=5, textvariable=variable)
            entry.grid(row=row, column=1)
            self.dimension_inputs.append((entry, enabled))
        placement_options = tk.Frame(table)
        placement_options.pack(fill="x")
        placement_options.columnconfigure(0, weight=1)
        table_options = tk.Frame(self.table_actions_section.content)
        table_options.pack(fill="x")
        table_options.columnconfigure(0, weight=1)
        self.take_multiple_check = self._add_check(table_options, "Allow taking multiple table cards at once", self.take_multiple_var, "Choose multiple shared table cards and take them into your hand as one action. Requires taking cards from the table.", row=10, column=0)
        self.discard_multiple_table_check = self._add_check(table_options, "Allow discarding multiple table cards at once", self.discard_multiple_table_var, "Choose multiple shared table cards and one discard pile. Requires discarding individual table cards.", row=11, column=0)
        self.table_to_discard_var.trace_add("write", self.update_feature_controls)
        self.take_table_var.trace_add("write", self.update_feature_controls)
        self._add_check(table_options, "Allow playing multiple hand cards at once", self.play_multiple_var, "Choose multiple hand cards and play them face up in hand order at automatic positions. The entire group must fit.", row=9, column=0)
        self._add_check(table_options, "Take a selected table card into the current hand", self.take_table_var, "Move a selected table card into the current player's hand.", row=0, column=0)
        self.table_to_discard_check = self._add_check(table_options, "Discard a selected table card to discard pile", self.table_to_discard_var, "Move a selected table card directly to the discard pile.", row=1, column=0)
        self._add_check(table_options, "Let the current player clear the table", self.manual_cleanup_var, "Add an action that sends all table cards to the discard pile.", row=2, column=0)
        self._add_check(table_options, "Clear the table at round end", self.round_cleanup_var, "Automatically discard all table cards when the last player ends the round.", row=3, column=0)
        self._add_check(placement_options, "Play cards at specific table positions", self.positioned_play_var, "Choose an available empty position on the table when playing a card.", row=0, column=0)
        self._add_check(table_options, "Move cards between table positions", self.move_table_cards_var, "Move a card already on the table to another empty position.", row=5, column=0)
        self._add_check(placement_options, "Play cards in front of any player", self.play_in_front_var, "Show a separate card row for each player and allow targeted plays.", row=1, column=0)
        self.face_down_check = self._add_check(table_options, "Allow playing face-down cards", self.face_down_var, "Play a card face down. Requires Flipping cards.", row=7, column=0)
        self._add_check(table_options, "Move face-up card sequences", self.move_sequences_var, "Move a face-up card and the cards below it together in the same column.", row=8, column=0)

        deck_recycle = tk.Checkbutton(
            discard_pile,
            text="Allow manual recycling into an empty draw pile",
            variable=self.recycle_discard_var,
            wraplength=280,
            justify="left",
            anchor="w",
        )
        add_tooltip(deck_recycle, "Add a manual recycle action. Linked recycling in Draw piles restricts its discard source.").pack(anchor="w", pady=(5, 0))
        discard_counts = tk.Frame(discard_pile)
        discard_counts.pack(anchor="w", fill="x", pady=(5, 0))
        add_tooltip(tk.Label(discard_counts, text="Shared discard piles:"), "Number of discard piles accessible to all players.").grid(row=0, column=0, sticky="w")
        tk.Spinbox(discard_counts, from_=1, to=20, width=5, textvariable=self.shared_discard_count_var).grid(row=0, column=1, padx=(6, 12))
        self.initial_discards = InitialDiscardSettings(discard_pile, self.settings,
                                                       self.shared_discard_count_var, self.category_changed)
        tk.Label(discard_counts, text="Personal discards per player:").grid(row=1, column=0, sticky="w")
        tk.Spinbox(discard_counts, from_=0, to=20, width=5, textvariable=self.personal_discard_count_var).grid(row=1, column=1, padx=(6, 12))


        occupied_row = tk.Frame(placement_options)
        occupied_row.grid(row=2, column=0, sticky="w", pady=(3, 0))
        add_tooltip(tk.Label(occupied_row, text="Occupied spot:"), "Choose what happens if a selected table position already contains a card.").pack(side="left")
        add_tooltip(tk.OptionMenu(occupied_row, self.occupied_slot_action_var, "invalid", "swap"), "Invalid blocks the play; swap exchanges the hand card with the table card.").pack(side="left")

        chip_toggle = tk.Checkbutton(
            chips,
            text="Enable Chip Accounts",
            variable=self.chip_accounts_var,
            command=self.update_chip_settings_controls,
        )
        add_tooltip(chip_toggle, "Enable per-player chip balances and a shared pot for betting-style play.").pack(anchor="w")
        self.shared_chips_check = tk.Checkbutton(chips, text="Shared chips within team", variable=self.shared_chips_var)
        self.shared_chips_check.pack(anchor="w")
        self.chip_settings_frame = tk.Frame(chips)
        add_tooltip(tk.Label(self.chip_settings_frame, text="Minimum bet:"), "Reference minimum amount for a chip bet.").grid(
            row=0, column=0, sticky="w", padx=(0, 8)
        )
        add_tooltip(tk.Spinbox(
            self.chip_settings_frame,
            from_=1,
            to=1000000,
            width=10,
            textvariable=self.minimum_bet_var,
        ), "Minimum chip amount a player must put into the pot.").grid(row=0, column=1, sticky="w")
        add_tooltip(tk.Label(self.chip_settings_frame, text="Starting balance:"), "Chips each player receives in a new game.").grid(
            row=1, column=0, sticky="w", padx=(0, 8)
        )
        add_tooltip(tk.Spinbox(
            self.chip_settings_frame,
            from_=0,
            to=1000000000,
            width=10,
            textvariable=self.starting_balance_var,
        ), "Starting number of chips assigned to each player's account.").grid(row=1, column=1, sticky="w")
        add_tooltip(tk.Checkbutton(
            self.chip_settings_frame,
            text="Require other players to approve taking the pot",
            variable=self.pot_confirmation_var,
        ), "Require approval from every other player before the pot can be collected.").grid(row=2, column=0, columnspan=2, sticky="w", pady=(5, 0))

        tk.Checkbutton(self.chip_settings_frame, text="Reset chip accounts on game restart",
                       variable=self.reset_chips_var, wraplength=280, justify="left").grid(
                           row=3, column=0, columnspan=2, sticky="w", pady=(5, 0))

        tk.Checkbutton(self.chip_settings_frame, text="Allow partial pot withdrawals", variable=self.partial_pot_var,
                       wraplength=280, justify="left").grid(row=4, column=0, columnspan=2, sticky="w", pady=(5, 0))

        tk.Checkbutton(self.chip_settings_frame, text="Allow splitting the pot with custom amounts",
                       variable=self.split_pot_var, wraplength=280, justify="left").grid(
                           row=5, column=0, columnspan=2, sticky="w", pady=(5, 0))

        personal = section("Personal piles on table")
        self.personal_piles = PersonalPileSettings(personal, self.settings, self.players_var, self.category_layout.schedule_layout, self.player_name)

        roles = section("Roles/teams")
        self.roles_teams = RolesTeamsSettings(roles, self.settings, self.players_var,
                                             self.custom_names_var, self.player_name,
                                             self.category_layout.schedule_layout)

        self.personal_piles.roles = self.roles_teams
        for variable in (self.roles_teams.enabled_var, self.roles_teams.teams_var, self.roles_teams.dealer_var):
            variable.trace_add("write", self.personal_piles.update_states)
        self.personal_piles.update_states()

        interactions = section("Player interactions")
        self.interactions = InteractionSettings(interactions, self.settings, self.chip_accounts_var, self.discard_enabled_var)

        visibility = section("Cards visibility")
        self.cards_visibility = CardsVisibilitySettings(visibility, self.settings, self.players_var, self.player_name, self.roles_teams)

        leaving = section("Leaving session")
        self.player_leaving = PlayerLeavingSettings(leaving, self.settings, self.score_var, self.chip_accounts_var, self.score_limits)

        turns = section("Turn order")
        tk.Checkbutton(turns, text="Limit cards drawn per turn", variable=self.draw_limit_var,
                       wraplength=280, justify="left").pack(anchor="w")
        draw_limit_row = tk.Frame(turns)
        draw_limit_row.pack(anchor="w", padx=18, pady=(0, 5))
        tk.Label(draw_limit_row, text="Maximum draws:").pack(side="left")
        self.draw_limit_input = tk.Spinbox(draw_limit_row, from_=0, to=100000, width=6, textvariable=self.draw_limit_count_var)
        self.draw_limit_input.pack(side="left", padx=5)
        self.draw_limit_var.trace_add("write", self.update_draw_limit_controls)
        self.update_draw_limit_controls()
        tk.Checkbutton(turns, text="Require draws before ending turn", variable=self.draw_minimum_var,
                       wraplength=280, justify="left").pack(anchor="w")
        minimum_row = tk.Frame(turns)
        minimum_row.pack(anchor="w", padx=18, pady=(0, 5))
        tk.Label(minimum_row, text="Minimum draws:").pack(side="left")
        self.draw_minimum_input = tk.Spinbox(minimum_row, from_=0, to=100000, width=6, textvariable=self.draw_minimum_count_var)
        self.draw_minimum_input.pack(side="left", padx=5)
        self.empty_draw_waiver_check = tk.Checkbutton(turns, text="Waive minimum when no draw supply remains",
            variable=self.empty_draw_waiver_var, wraplength=280, justify="left")
        self.empty_draw_waiver_check.pack(anchor="w", padx=18)
        self.draw_before_play_check = tk.Checkbutton(turns, text="Meet draw minimum before playing cards",
            variable=self.draw_before_play_var, wraplength=280, justify="left")
        self.draw_before_play_check.pack(anchor="w", padx=18)
        self.draw_minimum_var.trace_add("write", self.update_draw_minimum_controls)
        self.update_draw_minimum_controls()
        tk.Checkbutton(turns, text="No drawing after playing a card", variable=self.block_draw_after_play_var,
                       wraplength=280, justify="left").pack(anchor="w")
        tk.Checkbutton(turns, text="Limit cards played per turn", variable=self.play_limit_var,
                       wraplength=280, justify="left").pack(anchor="w")
        play_limit_row = tk.Frame(turns)
        play_limit_row.pack(anchor="w", padx=18, pady=(0, 5))
        tk.Label(play_limit_row, text="Maximum plays:").pack(side="left")
        self.play_limit_input = tk.Spinbox(play_limit_row, from_=0, to=100000, width=6, textvariable=self.play_limit_count_var)
        self.play_limit_input.pack(side="left", padx=5)
        self.play_limit_var.trace_add("write", self.update_play_limit_controls)
        self.update_play_limit_controls()
        self.individual_play_limits = IndividualPlayLimitSettings(turns, self.settings, self.players_var,
            self.play_limit_var, self.category_changed, self.player_name)
        self.individual_draw_minimums = IndividualDrawMinimumSettings(turns, self.settings, self.players_var,
            self.draw_minimum_var, self.category_changed, self.player_name)
        self.individual_draw_limits = IndividualDrawLimitSettings(turns, self.settings, self.players_var,
            self.draw_limit_var, self.category_changed, self.player_name)
        tk.Checkbutton(turns, text="Limit hand size when ending turn", variable=self.hand_limit_var,
                       wraplength=280, justify="left").pack(anchor="w")
        hand_limit_row = tk.Frame(turns)
        hand_limit_row.pack(anchor="w", padx=18, pady=(0, 5))
        tk.Label(hand_limit_row, text="Maximum cards:").pack(side="left")
        self.hand_limit_input = tk.Spinbox(hand_limit_row, from_=0, to=100000, width=6, textvariable=self.hand_limit_count_var)
        self.hand_limit_input.pack(side="left", padx=5)
        self.hand_limit_var.trace_add("write", self.update_hand_limit_controls)
        self.update_hand_limit_controls()
        tk.Label(turns, text="Cards may exceed this limit during the turn. Zero requires an empty hand to end the turn.",
                 wraplength=280, justify="left").pack(anchor="w")
        self.individual_hand_limits = IndividualHandLimitSettings(turns, self.settings, self.players_var,
            self.hand_limit_var, self.category_changed, self.player_name)
        self.starting_player = StartingPlayerSettings(turns, self.settings, self.players_var,
                                                      self.category_changed, self.player_name)
        add_tooltip(tk.Checkbutton(turns, text="Allow skipping the next player",
                                  variable=self.skip_next_player_var, wraplength=280, justify="left"),
                    "End the current turn and skip one active player in the current direction. "
                    "Requires at least two active players.").pack(anchor="w")
        add_tooltip(tk.Checkbutton(turns, text="Allow reversing turn direction",
                                  variable=self.reverse_turn_order_var, wraplength=280, justify="left"),
                    "Reverse the order for subsequent turns without ending the current turn.").pack(anchor="w")
        add_tooltip(tk.Checkbutton(turns, text="Allow choosing the next player",
                                  variable=self.choose_next_player_var, wraplength=280, justify="left"),
                    "Allow handing the turn to any active player, including the current player. "
                    "Manual handoff does not end a round or clear the table.").pack(anchor="w")

        draw_piles = section("Draw piles")
        self.draw_pile_settings = DrawPileSettings(draw_piles, self.settings, self.players_var)
        self.personal_piles.source_options = lambda owner: ["main"] + (
            [row["id"].get() for row in self.draw_pile_settings.rows
             if row["owner"].get() in ("Shared", f"Player {owner + 1}")]
            if self.draw_pile_settings.enabled.get() else [])

        self.initial_table.source_options = lambda: ["main"] + (
            [row["id"].get() for row in self.draw_pile_settings.rows if row["owner"].get() == "Shared"]
            if self.draw_pile_settings.enabled.get() else [])

        self.initial_discards.source_options = self.initial_table.source_options

        special = section("Special actions")
        self.special_actions = SpecialActionsSettings(special, self.settings, self.discard_enabled_var)

        flipping = section("Flipping cards")
        self.flipping = FlippingSettings(flipping, self.settings, self.table_enabled_var, self.play_in_front_var)

        self.flipping.enabled.trace_add("write", self.update_feature_controls)

        self.section_states = {
            "Hand": (self.hand_reordering_var,),
            "Starting hands": (self.initial_hands.enabled,),
            "Draw piles": (self.draw_pile_settings.enabled, self.draw_pile_settings.linked),
            "Turn order": (self.block_draw_after_play_var, self.play_limit_var, self.draw_minimum_var, self.draw_limit_var, self.hand_limit_var, self.starting_player.active, self.choose_next_player_var, self.reverse_turn_order_var, self.skip_next_player_var),
            "Flipping cards": (self.flipping.enabled,),
            "Special actions": (self.special_actions.enabled,),
            "Scoring": (self.score_var,),
            "Chip accounts": (self.chip_accounts_var,),
            "Discard pile": (self.discard_enabled_var,),
            "Table": (self.table_enabled_var,),
            "Personal piles on table": (self.personal_piles.enabled_var,),
            "Roles/teams": (self.roles_teams.enabled_var,),
            "Player interactions": (self.interactions.enabled,),
            "Cards visibility": (self.cards_visibility.enabled,),
            "Leaving session": (self.player_leaving.enabled, self.player_leaving.allow_return),
        }
        for variables in self.section_states.values():
            for variable in variables:
                variable.trace_add("write", self.update_section_colors)
        self.color_categories_var.trace_add("write", self.update_section_colors)
        self.update_section_colors()

        for variable in (self.roles_teams.enabled_var, self.roles_teams.teams_var,
                         self.score_var, self.chip_accounts_var):
            variable.trace_add("write", self.update_team_options)
        self.update_team_options()
        self.score_var.trace_add("write", self.update_confirmation_control)
        self.update_confirmation_control()
        self.update_discard_draw_controls()
        self.update_chip_settings_controls()
        self.update_feature_controls()

    def update_section_colors(self, *_):
        for section in self.sections:
            section.set_enabled_indicator(any(variable.get() for variable in self.section_states[section.title]), self.color_categories_var.get())

    def update_team_options(self, *_):
        teams = self.roles_teams.enabled_var.get() and self.roles_teams.teams_var.get()
        self.shared_chips_check.configure(state="normal" if teams and self.chip_accounts_var.get() else "disabled")
        for check in (self.shared_score_check, self.team_score_check):
            check.configure(state="normal" if teams and self.score_var.get() else "disabled")

    def category_changed(self):
        self.category_layout.schedule_layout()
        self.root.after_idle(self.fit_window)

    def preferred_width(self):
        return self.category_layout.preferred_width() + 20

    def update_feature_controls(self, *_):
        for frame, enabled in ((self.table_settings_section.content, self.table_enabled_var.get()),
                               (self.table_actions_section.content, self.table_enabled_var.get()),
                               (self.discard_options, self.discard_enabled_var.get())):
            self._set_controls_enabled(frame, enabled)
        self._set_controls_enabled(self.table_dimensions, self.table_enabled_var.get() and self.table_limits_var.get())
        for entry, enabled in self.dimension_inputs:
            entry.configure(state="normal" if self.table_enabled_var.get() and self.table_limits_var.get() and enabled.get() else "disabled")
        self.update_discard_draw_controls()
        self.discard_multiple_table_check.configure(state="normal" if self.table_enabled_var.get() and self.discard_enabled_var.get() and self.table_to_discard_var.get() else "disabled")
        self.take_multiple_check.configure(state="normal" if self.table_enabled_var.get() and self.take_table_var.get() else "disabled")
        self.face_down_check.configure(state="normal" if self.table_enabled_var.get() and self.flipping.enabled.get() else "disabled")
        self.table_to_discard_check.configure(
            state="normal" if self.table_enabled_var.get() and self.discard_enabled_var.get() else "disabled"
        )

    def _set_controls_enabled(self, frame, enabled):
        for widget in frame.winfo_children():
            if "state" in widget.keys():
                widget.configure(state="normal" if enabled else "disabled")
            self._set_controls_enabled(widget, enabled)

    def _add_check(self, parent, label, variable, help_text="", row=0, column=0):
        check = add_tooltip(
            tk.Checkbutton(
                parent, text=label, variable=variable, wraplength=260,
                justify="left", anchor="w",
            ),
            help_text,
        )
        check.grid(row=row, column=column, sticky="w", padx=3, pady=2)
        return check

    def update_confirmation_control(self, *_):
        self.confirmation_check.config(state="normal" if self.score_var.get() else "disabled")
        self.reduce_score_check.config(state="normal" if self.score_var.get() else "disabled")
        self.custom_score_check.config(state="normal" if self.score_var.get() else "disabled")

    def update_discard_draw_controls(self):
        self.discard_draw_mode_menu.config(
            state="normal" if self.discard_enabled_var.get() and self.draw_from_discard_var.get() else "disabled"
        )

    def update_chip_settings_controls(self):
        self.chip_settings_frame.pack(anchor="w", padx=(22, 0))
        self._set_controls_enabled(self.chip_settings_frame, self.chip_accounts_var.get())

    def toggle(self):
        expanded = not self.expanded_var.get()
        self.expanded_var.set(expanded)
        if expanded:
            self.frame.grid()
            self.button.config(text="Game Settings ▾")
        else:
            self.frame.grid_remove()
            self.button.config(text="Game Settings ▸")
        self.root.after_idle(self.fit_window)

    def update_draw_limit_controls(self, *_):
        self.draw_limit_input.configure(state="normal" if self.draw_limit_var.get() else "disabled")

    def update_draw_minimum_controls(self, *_):
        state = "normal" if self.draw_minimum_var.get() else "disabled"
        self.draw_minimum_input.configure(state=state)
        self.empty_draw_waiver_check.configure(state=state)
        self.draw_before_play_check.configure(state=state)

    def update_play_limit_controls(self, *_):
        self.play_limit_input.configure(state="normal" if self.play_limit_var.get() else "disabled")

    def update_hand_limit_controls(self, *_):
        self.hand_limit_input.configure(state="normal" if self.hand_limit_var.get() else "disabled")

    def values(self):
        minimum_bet = int(self.minimum_bet_var.get())
        starting_balance = int(self.starting_balance_var.get())
        shared_discard_count = int(self.shared_discard_count_var.get())
        rows, columns = int(self.table_rows_var.get()), int(self.table_columns_var.get())
        return {
            "allow_choose_next_player": self.choose_next_player_var.get(),
            "enable_turn_draw_minimum": self.draw_minimum_var.get(),
            "turn_draw_minimum": int(self.draw_minimum_count_var.get()),
            "waive_draw_minimum_when_empty": self.empty_draw_waiver_var.get(),
            "require_draw_minimum_before_play": self.draw_before_play_var.get(),
            "block_draw_after_play": self.block_draw_after_play_var.get(),
            "enable_turn_play_limit": self.play_limit_var.get(),
            "turn_play_limit": int(self.play_limit_count_var.get()),
            "enable_turn_draw_limit": self.draw_limit_var.get(),
            "turn_draw_limit": int(self.draw_limit_count_var.get()),
            "enable_end_turn_hand_limit": self.hand_limit_var.get(),
            "end_turn_hand_limit": int(self.hand_limit_count_var.get()),
            **self.individual_hand_limits.values(),
            **self.individual_draw_limits.values(),
            **self.individual_play_limits.values(),
            **self.individual_draw_minimums.values(),
            "allow_reverse_turn_order": self.reverse_turn_order_var.get(),
            "allow_skip_next_player": self.skip_next_player_var.get(),
            "allow_play_multiple_cards": self.play_multiple_var.get(),
            "allow_discard_multiple_cards": self.discard_multiple_var.get(),
            "allow_take_multiple_cards": self.take_multiple_var.get(),
            "allow_discard_multiple_table_cards": self.discard_multiple_table_var.get(),
            "limit_table_rows": self.limit_rows_var.get(),
            "limit_table_columns": self.limit_columns_var.get(),
            "enable_table_limits": self.table_limits_var.get(),
            "max_table_rows": rows, "max_table_columns": columns,
            **self.score_limits.values(),
            **self.player_leaving.values(),
            **self.special_actions.values(),
            **self.draw_pile_settings.values(),
            **self.initial_table.values(),
            **self.initial_discards.values(),
            **self.initial_hands.values(),
            **self.starting_player.values(),
            **self.flipping.values(),
            "allow_hand_reordering": self.hand_reordering_var.get(),
            "allow_reduce_score": self.reduce_score_var.get(),
            "allow_custom_score_changes": self.custom_score_var.get(),
            "share_team_chips": self.shared_chips_var.get(),
            "share_team_score": self.shared_score_var.get(),
            "enable_team_score": self.team_score_var.get(),
            "enable_table": self.table_enabled_var.get(),
            "enable_discard_pile": self.discard_enabled_var.get(),
            "save_discard_on_exit": self.save_discard_var.get(),
            "enable_score_counter": self.score_var.get(),
            "require_point_confirmation": self.score_var.get() and self.confirmation_var.get(),
            "allow_take_from_table": self.take_table_var.get(),
            "allow_move_table_card_to_discard": self.table_to_discard_var.get(),
            "allow_manual_table_cleanup": self.manual_cleanup_var.get(),
            "clear_table_on_round_end": self.round_cleanup_var.get(),
            "allow_positioned_play": self.positioned_play_var.get(),
            "allow_move_cards_on_table": self.move_table_cards_var.get(),
            "allow_move_table_sequences": self.move_sequences_var.get(),
            "allow_face_down_table_cards": self.face_down_var.get(),
            "allow_recycle_discard_to_deck": self.recycle_discard_var.get(),
            "shared_discard_pile_count": shared_discard_count,
            "personal_discard_pile_count": int(self.personal_discard_count_var.get()),
            **self.personal_piles.values(),
            **self.roles_teams.values(),
            **self.interactions.values(),
            **self.cards_visibility.values(),
            "allow_play_in_front_of_players": self.play_in_front_var.get(),
            "allow_draw_from_discard": self.draw_from_discard_var.get(),
            "draw_from_discard_mode": (
                "any" if self.discard_draw_mode_var.get() == "Take any card" else "top"
            ),
            "reset_chip_accounts_on_restart": self.reset_chips_var.get(),
            "enable_chip_accounts": self.chip_accounts_var.get(),
            "allow_partial_pot_withdrawal": self.partial_pot_var.get(),
            "allow_split_pot": self.split_pot_var.get(),
            "minimum_bet": minimum_bet,
            "starting_balance": starting_balance,
            "require_pot_withdrawal_confirmation": (
                self.chip_accounts_var.get() and self.pot_confirmation_var.get()
            ),
            "occupied_slot_action": self.occupied_slot_action_var.get(),
        }
