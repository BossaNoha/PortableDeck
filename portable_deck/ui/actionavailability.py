"""Translate Tkinter buttons/selection to the shared action-availability API."""
from ..core.actionavailability import ActionContext, action_availability

BUTTON_ACTIONS = {'draw_button': 'draw_card',
 'reveal_to_table_button': 'reveal_to_table',
 'reveal_many_button': 'reveal_many_to_table',
 'place_draw_face_down_button': 'place_draw_face_down',
 'discard_draw_cards_button': 'discard_draw_cards',
 'deal_draw_to_pile_button': 'deal_draw_to_personal_pile',
 'transfer_draw_cards_button': 'transfer_draw_cards',
 'new_deal_button': 'new_deal',
 'shared_offer_button': 'start_shared_offer',
 'search_draw_button': 'search_draw_pile',
 'peek_draw_button': 'peek_draw_pile',
 'deal_cards_button': 'deal_cards',
 'deal_to_size_button': 'deal_to_hand_size',
 'discard_whole_pile_button': 'discard_whole_personal_pile',
 'take_whole_pile_button': 'take_whole_personal_pile',
 'transfer_pile_button': 'transfer_personal_pile',
 'transfer_pile_cards_button': 'transfer_personal_cards',
 'take_pile_cards_button': 'take_personal_cards',
 'discard_pile_cards_button': 'discard_personal_cards',
 'draw_multiple_button': 'draw_cards',
 'draw_from_bottom_button': 'draw_from_bottom',
 'draw_random_cards_button': 'draw_random_cards',
 'return_table_cards_button': 'return_table_cards',
 'return_personal_cards_button': 'return_personal_cards',
 'draw_to_size_button': 'draw_to_hand_size',
 'shuffle_draw_button': 'shuffle_draw_deck',
 'next_button': 'end_turn',
 'choose_next_button': 'choose_next_player',
 'reverse_turn_button': 'reverse_turn_order',
 'skip_next_button': 'skip_next_player',
 'return_player_button': 'return_player',
 'discard_button': 'discard_card',
 'play_button': 'play_card',
 'play_multiple_button': 'play_cards',
 'take_multiple_button': 'take_table_cards',
 'discard_multiple_table_button': 'discard_table_cards',
 'discard_multiple_button': 'discard_cards',
 'play_face_down_button': 'play_face_down',
 'personal_pile_button': 'play_personal_pile',
 'flip_hand_button': 'flip_hand_card',
 'play_at_spot_button': 'play_at_position',
 'take_table_button': 'take_table_card',
 'table_discard_button': 'discard_table_card',
 'peek_table_card_button': 'peek_table_card',
 'flip_table_card_button': 'flip_table_card',
 'move_table_card_button': 'move_table_card',
 'move_hand_card_button': 'move_hand_card',
 'point_button': 'request_point',
 'change_score_button': 'change_score',
 'reduce_score_button': 'reduce_score',
 'discard_draw_button': 'draw_from_discard',
 'recycle_discard_button': 'recycle_discard',
 'clear_table_button': 'clear_table',
 'leave_session_button': 'leave_session'}


def gui_action_bindings(gui):
    bindings = [(getattr(gui, name), action) for name, action in BUTTON_ACTIONS.items()
                if getattr(gui, name, None) is not None]
    chips = getattr(gui, "chip_bank_ui", None)
    if chips is not None:
        for name, action in (("buy_button", "buy_chips"), ("play_button", "play_chips"), ("take_button", "take_pot"), ("partial_button", "take_partial_pot"), ("split_button", "split_pot")):
            button = getattr(chips, name, None)
            if button is not None:
                bindings.append((button, action))
    for button in getattr(getattr(gui, "special_actions_ui", None), "buttons", []):
        bindings.append((button, button.action_id))
    return bindings


def action_reason(gui, button):
    action = next((action for widget, action in gui_action_bindings(gui) if widget is button), None)
    if action is None:
        return ""
    if action == "end_turn":
        return gui.session.end_turn_availability().reason
    if action == "skip_next_player":
        return gui.session.end_turn_availability(skip_next=True).reason
    if action == "choose_next_player":
        return gui.session.next_player_options().reason
    if action == "return_player":
        return gui.session.return_player_options().reason
    if (action == "play_at_position" and gui.selection.target_position is None
            and gui.selection.table_index is not None):
        action = "swap_table_card"
    context = ActionContext(hand_index=gui.selection.hand_index,
                            table_index=gui.selection.table_index,
                            target_position=gui.selection.target_position, draw_pile_id=getattr(gui, "draw_pile_id", "main"))
    return action_availability(gui.game, action, context).reason


def selected_action_available(gui, action):
    if action == "end_turn":
        return gui.session.end_turn_availability().allowed
    if action == "skip_next_player":
        return gui.session.end_turn_availability(skip_next=True).allowed
    if action == "choose_next_player":
        return gui.session.next_player_options().allowed
    if action == "return_player":
        return gui.session.return_player_options().allowed
    return action_availability(gui.game, action, ActionContext(
        hand_index=gui.selection.hand_index, table_index=gui.selection.table_index,
        target_position=gui.selection.target_position, draw_pile_id=getattr(gui, "draw_pile_id", "main"))).allowed


def refresh_action_availability(gui, actions=None):
    from .tooltip import Tooltip
    if actions is None and not hasattr(gui, "chip_bank_ui"):
        return
    for button, action in gui_action_bindings(gui):
        if actions is not None and action not in actions:
            continue
        button.configure(state="disabled" if action_reason(gui, button) else "normal")
        if not hasattr(button, "_availability_tooltip"):
            button._availability_tooltip = Tooltip(button, lambda b=button: action_reason(gui, b))
