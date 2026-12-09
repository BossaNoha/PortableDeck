"""Build the widgets that make up the main game window."""
import tkinter as tk
from .handframe import HandFrame
from .statuspanel import StatusPanel
from .tableframe import TableFrame
from .chipbankui import ChipBankUI
from .personalpilesui import PersonalPilesUI
from .interactionsui import InteractionsUI
from .handsvisibilityui import show_visible_hands
from .specialactionsui import SpecialActionsUI
from .drawpeekui import DrawPeekUI
from .rulesoverview import show_rules_overview
from .contextactions import ContextActions
from .cardcontextmenu import show_card_menu
from .carddrag import CardDrag
from ..app.deckpreview import show_deck_preview
from .cardactions import (
    clear_table, draw_card, discard_selected,
    move_selected_table_card_to_discard, move_selected_table_card,
    play_at_selected_spot, play_selected, take_selected_from_table, draw_from_discard,
    play_selected_face_down, flip_selected_table_card, recycle_discard_into_deck,
)

class GameGUIBuilder:
    def build_game_interface(self):
        self.options_bar = tk.Frame(self.root)
        self.options_bar.pack(fill="x", padx=10, pady=(6, 0))
        self.options_button = tk.Menubutton(self.options_bar, text="Options", relief="raised")
        self.options_menu = tk.Menu(self.options_button, tearoff=False)
        self.options_menu.add_command(label="Save", command=self.save)
        self.options_menu.add_command(label="Save as", command=self.save_as)
        self.options_menu.add_separator()
        self.options_menu.add_command(label="Restart Game", command=self.restart)
        self.options_menu.add_separator()
        self.options_menu.add_command(label="Exit to Main Menu", command=self.exit_to_menu)
        self.options_menu.add_command(label="Exit to Desktop", command=self.exit_to_desktop)
        self.options_button.configure(menu=self.options_menu)
        self.options_button.pack(side="left")
        self.rules_overview_button = tk.Button(self.options_bar, text="Overview rules", command=lambda: show_rules_overview(self))
        self.rules_overview_button.pack(side="left", padx=(8, 0))
        self.layout_frame = tk.Frame(self.root)
        self.layout_frame.pack(fill="both", expand=True)
        self.left_frame = tk.Frame(self.layout_frame)
        self.left_frame.pack(side="left", fill="both", expand=True)
        self.right_frame = tk.Frame(self.layout_frame)
        self.right_frame.pack(side="right", fill="y", padx=(0, 10), pady=5)

        # Status, hand, actions, and log stay together on the left.
        self.status_panel = StatusPanel(self.left_frame, self.game)
        self.status_panel.pack(padx=10, pady=5, fill="x")

        self.hand_frame = HandFrame(self.left_frame, self)
        self.hand_frame.pack(padx=10, pady=5, fill="x")

        self.actions_frame = tk.LabelFrame(self.left_frame, text="Actions", padx=5, pady=5)
        self.actions_frame.pack(padx=10, pady=5, fill="x")
        self.card_actions_frame = tk.Frame(self.actions_frame)
        self.card_actions_frame.pack(fill="x")
        self.turn_actions_frame = tk.Frame(self.actions_frame)
        self.turn_actions_frame.pack(fill="x")

        self.log_frame = tk.LabelFrame(self.left_frame, text="Game Log", padx=5, pady=5)
        if self.show_game_log:
            self.log_frame.pack(padx=10, pady=5, fill="both", expand=True)

        self.log_text = tk.Text(self.log_frame, height=10, state="disabled")
        self.log_text.pack(fill="both", expand=True)

        self.table_frame = TableFrame(self.right_frame, self.game, selection=self.selection, view_state=self.table_view)
        self.table_frame.on_card_context = lambda event, index: show_card_menu(self, event, "table", index)
        if self.game.enable_table:
            self.table_frame.pack(fill="both", expand=True)
        else:
            self.right_frame.pack_forget()

        # ----- Action buttons -----
        self.draw_button = tk.Button(
            self.card_actions_frame,
            text="Draw Card",
            command=lambda: self.run_action(
                draw_card, self.game, self.hand_frame, self.render_log, self.status_panel, getattr(self, "draw_pile_id", "main")
            ),
        )
        self.draw_button.pack(side="left", padx=5)

        self.recycle_discard_button = None
        if self.game.allow_recycle_discard_to_deck:
            self.recycle_discard_button = tk.Button(
                self.card_actions_frame,
                text="Recycle Discard into Deck",
                command=lambda: self.run_action(
                    recycle_discard_into_deck, self.game, self.render_log,
                    self.status_panel, self.root, getattr(self, "draw_pile_id", "main"),
                ),
            )
            self.recycle_discard_button.pack(side="left", padx=5)

        self.discard_draw_button = None
        if self.game.allow_draw_from_discard:
            self.discard_draw_button = tk.Button(
                self.card_actions_frame,
                text="Take from Discard",
                command=lambda: self.run_action(
                    draw_from_discard,
                    self.game, self.hand_frame, self.render_log, self.status_panel, self.root,
                ),
            )
            self.discard_draw_button.pack(side="left", padx=5)

        self.discard_button = tk.Button(
            self.card_actions_frame,
            text="Discard Selected",
            command=lambda: self.run_action(
                discard_selected, self.game, self.hand_frame, self.render_log, self.status_panel
            ),
        )
        if self.game.enable_discard_pile:
            self.discard_button.pack(side="left", padx=5)
        if self.game.allow_hand_reordering:
            self.move_hand_card_button = tk.Button(self.card_actions_frame, text="Move card in hand…", command=self.move_selected_hand_card)
            self.move_hand_card_button.pack(side="left", padx=5)

        self.play_button = tk.Button(
            self.card_actions_frame,
            text="Play Selected Card",
            command=lambda: self.run_action(
                play_selected, self.game, self.hand_frame, self.table_frame, self.render_log, self.status_panel
            ),
        )
        if self.game.enable_table or (not self.game.enable_discard_pile and not self.game.enable_interactions):
            self.play_button.pack(side="left", padx=5)

        if self.game.enable_discard_pile and self.game.allow_discard_multiple_cards:
            self.discard_multiple_button = tk.Button(self.card_actions_frame, text="Discard multiple cards…", command=self.discard_multiple_cards)
            self.discard_multiple_button.pack(side="left", padx=5)

        if self.game.enable_table and self.game.allow_play_multiple_cards:
            self.play_multiple_button = tk.Button(self.card_actions_frame, text="Play multiple cards…", command=self.play_multiple_cards)
            self.play_multiple_button.pack(side="left", padx=5)

        if self.game.allow_face_down_table_cards:
            self.play_face_down_button = tk.Button(
                self.card_actions_frame,
                text="Play Selected Face Down",
                command=lambda: self.run_action(
                    play_selected_face_down, self.game, self.hand_frame,
                    self.table_frame, self.render_log, self.status_panel,
                ),
            )
            self.play_face_down_button.pack(side="left", padx=5)

        self.positioned_play_buttons = []
        if self.game.allow_positioned_play or self.game.allow_play_in_front_of_players:
            self.play_at_spot_button = tk.Button(
                self.card_actions_frame,
                text="Play at Selected Spot",
                command=lambda: self.run_action(
                    play_at_selected_spot,
                    self.game, self.hand_frame, self.table_frame, self.render_log, self.status_panel,
                ),
            )
            self.play_at_spot_button.pack(side="left", padx=5)
            self.positioned_play_buttons.append(self.play_at_spot_button)

        self.table_action_buttons = []
        if self.game.enable_table and self.game.enable_personal_piles and self.game.enable_discard_pile and self.game.allow_discard_whole_personal_pile:
            self.discard_whole_pile_button = tk.Button(self.card_actions_frame, text="Discard whole personal pile…", command=self.discard_whole_personal_pile)
            self.discard_whole_pile_button.pack(side="left", padx=5)
            self.table_action_buttons.append(self.discard_whole_pile_button)
        if self.game.enable_table and self.game.enable_personal_piles and self.game.allow_take_whole_personal_pile:
            self.take_whole_pile_button = tk.Button(self.card_actions_frame, text="Take whole personal pile…", command=self.take_whole_personal_pile)
            self.take_whole_pile_button.pack(side="left", padx=5)
            self.table_action_buttons.append(self.take_whole_pile_button)
        if self.game.enable_table and self.game.enable_personal_piles and self.game.enable_discard_pile and self.game.allow_discard_personal_cards:
            from .personalcardtransferui import PersonalCardTransferUI
            self.pile_discard_ui = PersonalCardTransferUI(self, action="discard_personal_cards")
            self.discard_pile_cards_button = tk.Button(self.card_actions_frame, text="Discard selected pile cards…", command=self.pile_discard_ui.show)
            self.discard_pile_cards_button.pack(side="left", padx=5)
        if self.game.enable_table and self.game.enable_personal_piles and self.game.allow_take_personal_cards:
            from .personalcardtransferui import PersonalCardTransferUI
            self.pile_take_ui = PersonalCardTransferUI(self, action="take_personal_cards")
            self.take_pile_cards_button = tk.Button(self.card_actions_frame, text="Take selected pile cards…", command=self.pile_take_ui.show)
            self.take_pile_cards_button.pack(side="left", padx=5)
        if self.game.enable_table and self.game.enable_personal_piles and self.game.allow_transfer_personal_cards:
            from .personalcardtransferui import PersonalCardTransferUI
            self.pile_cards_ui = PersonalCardTransferUI(self)
            self.transfer_pile_cards_button = tk.Button(self.card_actions_frame, text="Transfer selected pile cards…", command=self.pile_cards_ui.show)
            self.transfer_pile_cards_button.pack(side="left", padx=5)
        if self.game.enable_table and self.game.enable_personal_piles and self.game.allow_transfer_personal_piles:
            self.transfer_pile_button = tk.Button(self.card_actions_frame, text="Transfer personal pile…", command=self.transfer_personal_pile)
            self.transfer_pile_button.pack(side="left", padx=5)
            self.table_action_buttons.append(self.transfer_pile_button)
        if self.game.enable_table and self.game.enable_discard_pile and self.game.allow_move_table_card_to_discard and self.game.allow_discard_multiple_table_cards:
            self.discard_multiple_table_button = tk.Button(self.card_actions_frame, text="Discard multiple table cards…", command=self.discard_multiple_table_cards)
            self.discard_multiple_table_button.pack(side="left", padx=5)
            self.table_action_buttons.append(self.discard_multiple_table_button)
        if self.game.enable_table and self.game.allow_take_from_table and self.game.allow_take_multiple_cards:
            self.take_multiple_button = tk.Button(self.card_actions_frame, text="Take multiple table cards…", command=self.take_multiple_cards)
            self.take_multiple_button.pack(side="left", padx=5)
            self.table_action_buttons.append(self.take_multiple_button)
        if self.game.allow_take_from_table:
            self.take_table_button = tk.Button(
                self.card_actions_frame,
                text="Take Selected from Table",
                command=lambda: self.run_action(
                    take_selected_from_table,
                    self.game, self.table_frame, self.hand_frame, self.render_log, self.status_panel,
                ),
            )
            self.take_table_button.pack(side="left", padx=5)
            self.table_action_buttons.append(self.take_table_button)
        if self.game.allow_move_table_card_to_discard:
            self.table_discard_button = tk.Button(
                self.card_actions_frame,
                text="Move Selected to Discard",
                command=lambda: self.run_action(
                    move_selected_table_card_to_discard,
                    self.game, self.table_frame, self.render_log, self.status_panel,
                ),
            )
            self.table_discard_button.pack(side="left", padx=5)
            self.table_action_buttons.append(self.table_discard_button)
        if self.game.allow_move_cards_on_table or self.game.allow_move_table_sequences:
            self.move_table_card_button = tk.Button(
                self.card_actions_frame,
                text="Move Selected Table Card",
                command=lambda: self.run_action(
                    move_selected_table_card,
                    self.game, self.table_frame, self.render_log, self.status_panel,
                ),
            )
            self.move_table_card_button.pack(side="left", padx=5)
            self.table_action_buttons.append(self.move_table_card_button)
        if self.game.enable_table and self.game.enable_special_actions and self.game.allow_peek_table_card:
            self.peek_table_card_button = tk.Button(
                self.card_actions_frame, text="Peek at Selected Table Card…",
                command=self.peek_selected_table_card,
            )
            self.peek_table_card_button.pack(side="left", padx=5)
            self.table_action_buttons.append(self.peek_table_card_button)
        if self.game.can_flip_table_cards():
            self.flip_table_card_button = tk.Button(
                self.card_actions_frame,
                text="Flip Selected Table Card",
                command=lambda: self.run_action(
                    flip_selected_table_card, self.game, self.table_frame,
                    self.render_log, self.status_panel,
                ),
            )
            self.flip_table_card_button.pack(side="left", padx=5)
            self.table_action_buttons.append(self.flip_table_card_button)
        if self.game.allow_manual_table_cleanup:
            self.clear_table_button = tk.Button(
                self.card_actions_frame,
                text="Clear Table",
                command=lambda: self.run_action(
                    clear_table, self.game, self.table_frame, self.render_log, self.status_panel
                ),
            )
            self.clear_table_button.pack(side="left", padx=5)
            self.table_action_buttons.append(self.clear_table_button)

        self.next_button = tk.Button(
            self.turn_actions_frame,
            text="Next Turn",
            command=self.next_turn,
        )
        self.next_button.pack(side="left", padx=5)
        if self.game.allow_skip_next_player:
            self.skip_next_button = tk.Button(self.turn_actions_frame, text="Skip next player", command=lambda: self.next_turn(skip_next=True))
            self.skip_next_button.pack(side="left", padx=5)
        if self.game.allow_reverse_turn_order:
            self.reverse_turn_button = tk.Button(self.turn_actions_frame, text="Reverse turn direction", command=self.reverse_turn_order)
            self.reverse_turn_button.pack(side="left", padx=5)
        if self.game.allow_choose_next_player:
            self.choose_next_button = tk.Button(self.turn_actions_frame, text="Pass turn to…", command=self.choose_next_player)
            self.choose_next_button.pack(side="left", padx=5)

        if self.game.enable_undo:
            self.undo_button = tk.Button(
                self.turn_actions_frame,
                text="Undo",
                command=self.undo,
                state="disabled",
            )
            self.undo_button.pack(side="left", padx=5)

        self.view_deck_button = tk.Button(
            self.turn_actions_frame,
            text="View Full Deck",
            command=lambda: show_deck_preview(self.root, self.game.deck),
        )
        self.view_deck_button.pack(side="left", padx=5)

        self.chip_bank_ui = ChipBankUI(self, self.turn_actions_frame)

        if self.game.score_enabled:
            self.point_button = tk.Button(
                self.turn_actions_frame,
                text="Request Point",
                command=self.request_current_point,
            )
            self.point_button.pack(side="left", padx=5)
            if self.game.allow_custom_score_changes:
                self.change_score_button = tk.Button(self.turn_actions_frame, text="Change score…", command=self.change_current_score)
                self.change_score_button.pack(side="left", padx=5)
            if self.game.allow_reduce_score:
                self.reduce_score_button = tk.Button(self.turn_actions_frame, text="Reduce score", command=self.reduce_current_score)
                self.reduce_score_button.pack(side="left", padx=5)

        self.personal_piles_ui = PersonalPilesUI(self)
        if self.game.enable_table and self.game.enable_personal_piles:
            self.personal_pile_button = tk.Button(
                self.card_actions_frame, text="Play to Personal Pile",
                command=self.personal_piles_ui.choose_destination,
            )
            self.personal_pile_button.pack(side="left", padx=5)

        if self.game.enable_interactions:
            self.interactions_ui = InteractionsUI(self)

        if self.game.enable_flipping and self.game.allow_flip_hand:
            self.flip_hand_button = tk.Button(self.card_actions_frame, text="Flip Selected Hand Card", command=self.flip_current_hand_card)
            self.flip_hand_button.pack(side="left", padx=5)

        if self.game.enable_cards_visibility or (self.game.enable_flipping and self.game.allow_flip_hand):
            self.visible_hands_button = tk.Button(self.turn_actions_frame, text="View hands", command=lambda: show_visible_hands(self))
            self.visible_hands_button.pack(side="left", padx=5)

        if self.game.enable_player_leaving:
            self.leave_session_button = tk.Button(self.turn_actions_frame, text="Leave session", command=self.leave_current_player)
            self.leave_session_button.pack(side="left", padx=5)

        if self.game.enable_player_return:
            self.return_player_button = tk.Button(self.turn_actions_frame, text="Return player back to game", command=self.choose_returning_player)
            self.return_player_button.pack(side="left", padx=5)

        if self.game.enable_special_actions:
            self.special_actions_ui = SpecialActionsUI(self)
            if self.game.allow_reveal_to_table:
                self.reveal_to_table_button = tk.Button(self.card_actions_frame, text="Reveal top card to table", command=self.reveal_to_table)
                self.reveal_to_table_button.pack(side="left", padx=5)
            if self.game.allow_reveal_to_table and self.game.allow_reveal_multiple_cards:
                self.reveal_many_button = tk.Button(self.card_actions_frame, text="Reveal multiple cards…", command=self.reveal_multiple_cards)
                self.reveal_many_button.pack(side="left", padx=5)
            if self.game.allow_place_draw_face_down:
                self.place_draw_face_down_button = tk.Button(self.card_actions_frame, text="Place draw cards face down…", command=self.place_draw_cards_face_down)
                self.place_draw_face_down_button.pack(side="left", padx=5)
            if self.game.allow_discard_draw_cards:
                self.discard_draw_cards_button = tk.Button(self.card_actions_frame, text="Discard top draw cards…", command=self.discard_draw_cards)
                self.discard_draw_cards_button.pack(side="left", padx=5)
            if self.game.allow_deal_draw_to_personal_pile:
                self.deal_draw_to_pile_button = tk.Button(self.card_actions_frame, text="Deal draw cards to personal pile…", command=self.deal_draw_to_personal_pile)
                self.deal_draw_to_pile_button.pack(side="left", padx=5)
            if self.game.allow_transfer_draw_cards:
                self.transfer_draw_cards_button = tk.Button(self.card_actions_frame, text="Move cards between draw piles…", command=self.transfer_draw_cards)
                self.transfer_draw_cards_button.pack(side="left", padx=5)
            if self.game.allow_return_table_cards:
                self.return_table_cards_button = tk.Button(self.card_actions_frame, text="Return table cards to draw pile…", command=self.return_table_cards)
                self.return_table_cards_button.pack(side="left", padx=5)
            if self.game.allow_return_personal_cards:
                self.return_personal_cards_button = tk.Button(self.card_actions_frame, text="Return personal-pile cards to draw pile…", command=self.return_personal_cards)
                self.return_personal_cards_button.pack(side="left", padx=5)
            if self.game.allow_new_deal:
                self.new_deal_button = tk.Button(self.card_actions_frame, text="New deal…", command=self.new_deal)
                self.new_deal_button.pack(side="left", padx=5)
            if self.game.allow_search_draw_pile:
                from .drawsearchui import DrawSearchUI
                self.search_ui = DrawSearchUI(self)
                self.search_draw_button = tk.Button(self.card_actions_frame, text="Search draw pile…", command=self.search_ui.show)
                self.search_draw_button.pack(side="left", padx=5)
            if self.game.allow_peek_draw_pile:
                self.peek_ui = DrawPeekUI(self)
                self.peek_draw_button = tk.Button(self.card_actions_frame, text="Peek at draw cards…", command=self.peek_ui.show)
                self.peek_draw_button.pack(side="left", padx=5)
            if self.game.allow_shared_offer:
                self.shared_offer_button = tk.Button(self.card_actions_frame, text="Open shared offer", command=self.start_shared_offer)
                self.shared_offer_button.pack(side="left", padx=5)
            if self.game.allow_deal_to_hand_size:
                self.deal_to_size_button = tk.Button(self.card_actions_frame, text="Deal to hand size…", command=self.deal_to_hand_size)
                self.deal_to_size_button.pack(side="left", padx=5)
            if self.game.allow_deal_cards:
                self.deal_cards_button = tk.Button(self.card_actions_frame, text="Deal cards…" if self.game.allow_choose_deal_recipients else "Deal to active players…", command=self.deal_cards)
                self.deal_cards_button.pack(side="left", padx=5)
            if self.game.allow_draw_to_hand_size:
                self.draw_to_size_button = tk.Button(self.card_actions_frame, text="Draw to hand size…", command=self.draw_to_hand_size)
                self.draw_to_size_button.pack(side="left", padx=5)
            if self.game.allow_draw_random_cards:
                self.draw_random_cards_button = tk.Button(self.card_actions_frame, text="Draw random cards…", command=self.draw_random_cards)
                self.draw_random_cards_button.pack(side="left", padx=5)
            if self.game.allow_draw_from_bottom:
                self.draw_from_bottom_button = tk.Button(self.card_actions_frame, text="Draw from bottom…", command=self.draw_from_bottom)
                self.draw_from_bottom_button.pack(side="left", padx=5)
            if self.game.allow_draw_multiple_cards:
                self.draw_multiple_button = tk.Button(self.card_actions_frame, text="Draw multiple cards…", command=self.draw_multiple_cards)
                self.draw_multiple_button.pack(side="left", padx=5)
            if self.game.allow_shuffle_draw_deck:
                self.shuffle_draw_button = tk.Button(self.card_actions_frame, text="Shuffle draw deck", command=self.shuffle_draw_deck)
                self.shuffle_draw_button.pack(side="left", padx=5)

        if self.contextual_session_actions:
            self.context_actions = ContextActions(self)

        self.table_frame.on_availability_changed = self.refresh_action_availability

        self.card_drag = CardDrag(self)
        self.table_frame.on_drag_bind = lambda widget, index: self.card_drag.bind(widget, "table", index)

        # Initialize GUI
        self.session.run(self.handle_turn_start)
        self.update_point_button()
        self.update_undo_button()
        self.update_chip_action_buttons()
        self.update_leave_button()
        self.checkpoint()

