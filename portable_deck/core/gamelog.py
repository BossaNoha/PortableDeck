"""Core-owned game events and their public text representation."""
import copy


def format_game_event(event):
    """Format public output only; private peek/draw results never enter this text."""
    action = event["action"]
    player = event.get("player", "")
    card = event.get("card", "a card")
    target = event.get("target", "another player")
    amount = event.get("amount", 0)
    if action == "table_operation":
        return f"{player}: {event['message']}"
    if action == "group_open":
        return f"Opened {event['mode']} for {event['count']} players."
    if action == "group_submit":
        return f"Sealed choices received: {event['count']}."
    if action == "group_reveal":
        return "Revealed group choices: " + "; ".join(
            f"{number}. {', '.join(cards)}" for number, cards in enumerate(event["choices"], 1))
    if action in ("group_table_reveal", "group_phase_reveal"):
        label = "Revealed phases" if action == "group_phase_reveal" else "Revealed table choices"
        return f"{label}: " + "; ".join(
            f"{player}: {', '.join(cards)}" for player, cards in event["choices"])
    if action == "group_ballot":
        label = "Ballot totals" if event["disclosure"] == "summary" else "Revealed votes"
        return f"{label}: " + "; ".join(f"{key}: {value}" for key, value in event["results"])
    if action == "group_winner":
        return f"Winning response {event['response']} was submitted by {event['author']}."
    if action == "group_pass_hands":
        return f"All active players passed their remaining hands {event['direction']}."
    if action == "group_close":
        return "Closed the group round."
    if action == "discard_personal_cards":
        return f"{player} discarded {event['count']} selected cards from {event['source']} pile {event['source_pile']} to {event['destination']}."
    if action == "take_personal_cards":
        return f"{player} took {event['count']} selected cards from {event['source']} pile {event['source_pile']} into their hand."
    if action == "transfer_personal_cards":
        return f"{player} moved {event['count']} selected cards from {event['source']} pile {event['source_pile']} to {target} pile {event['target_pile']}."
    if action == "return_personal_cards":
        return f"{player} returned {event['count']} cards from {event['source']} pile {event['source_pile']} to the {event['destination_end']} of {event['draw_pile_id']}."
    if action == "return_table_cards":
        return f"{player} returned {event['count']} table cards to the {event['destination_end']} of {event['draw_pile_id']}."
    if action == "transfer_draw_cards":
        return f"{player} moved {event['count']} cards from {event['source_id']} to the {event['destination_end']} of {event['target_id']}."
    if action == "deal_draw_to_personal_pile":
        return f"{player} dealt {card} from the draw pile to {event['owner']} pile {event['pile']}."
    if action == "discard_draw_card":
        return f"{player} moved {card} from the draw pile to {event['destination']}."
    if action == "place_draw_face_down":
        return f"{player} placed a card from the draw pile face down on the table."
    if action == "reveal_to_table":
        return f"{player} revealed {card} from the draw pile onto the table."
    if action == "deal_cards" and "individual_counts" in event:
        summary = ", ".join(f"{name}: {count}" for name, count in event["individual_counts"])
        return f"{player} dealt {event['total']} cards ({summary})."
    if action == "deal_to_hand_size" and "player_targets" in event:
        return f"{player} dealt {event['count']} cards to fill active hands to individual targets."
    if action == "deal_to_hand_size":
        return f"{player} dealt {event['count']} cards to bring active hands to {event['target_size']} cards."
    if action == "new_deal_started":
        return f"New deal started. {player} begins; match scores and chips are retained."
    if action == "card_exchange_offered":
        return f"{player} offered {event['count']} cards in an exchange with {target}."
    if action == "card_exchange_returned":
        return f"{player} proposed {event['count']} cards in return to {target}."
    if action == "card_exchange_completed":
        return f"{player} exchanged {event['offered_count']} cards for {event['returned_count']} cards with {target}."
    if action == "card_exchange_cancelled":
        return f"{player} cancelled the card exchange."
    if action == "card_exchange_expired":
        return "Card exchange cancelled because a committed hand or participant changed."
    if action == "draw_card_searched":
        return f"{player} took a chosen card from a draw pile."
    if action == "draw_multiple":
        return None  # History summary; individual draws already have public events.
    if action == "play":
        return f"{player} played {card} onto the table." if event.get("face_up", True) else f"{player} played a card face down onto the table."
    if action == "flip_hand_card":
        return f"{player} revealed {card}." if event.get("revealed") else f"{player} hid a hand card."
    if action == "flip_table_card":
        return f"Table card revealed: {card}." if event.get("face_up") else "Table card hidden."
    if action == "insert_hand_card":
        destination = "draw deck" if event["destination"] == "draw" else f"discard pile {event['pile_index'] + 1}"
        if event["destination"] == "draw" and event.get("draw_pile_id", "main") != "main":
            destination = f"draw pile {event['draw_pile_id']}"
        return f"{player} placed {card} at position {event['position']} in the {destination}."
    if action == "play_back_to_draw_pile" and event.get("draw_pile_id", "main") != "main":
        return f"{player} played {card}; it was shuffled into draw pile {event['draw_pile_id']}."
    if action == "recycle_discard" and "draw_pile_id" in event:
        return f"{player} recycled {event.get('count', 0)} cards from {event.get('source', 'discard')} into draw pile {event['draw_pile_id']}."
    if action in {"pot_split_requested", "pot_split_paid"}:
        distribution = ", ".join(f"{p['recipient']}: {p['amount']}" for p in event["payouts"])
        verb = "requested" if action == "pot_split_requested" else "paid"
        return f"{player} {verb} a pot split: {distribution}."
    if action == "pot_withdrawal_requested" and event.get("partial", False):
        return f"{player} requested {amount} chips from the pot for {event.get('recipient', '')}."
    if action == "point_requested":
        return f"{player} requested a score change of {event.get('delta', 1):+d}."
    if action in {"point_awarded", "score_reduced"}:
        return f"{player} had their score changed by {event.get('delta', 1 if action == 'point_awarded' else -1):+d}."
    if action == "discard":
        return f"{player} discarded {card} to {event.get('destination', 'the discard pile')}."
    messages = {
        "archive_card": f"{player} set aside a card in the hidden archive.",
        "mix_archive": f"{player} shuffled {event.get('count', 0)} archived cards into a draw pile.",
        "insert_private_draw": f"{player} privately placed a card into a draw pile.",
        "disguised_swap": f"{player} completed a private exchange.",
        "blind_swap": f"{player} performed a blind swap.",
        "draw_cards_bottomed": f"{player} moved {event.get('count', 0)} peeked draw cards to the bottom.",
        "draw_cards_reordered": f"{player} rearranged {event.get('count', 0)} top draw cards.",
        "hand_reordered": f"{player} rearranged their hand.",
        "draw_card_random": f"{player} drew a random card from the draw pile.",
        "draw_card_from_bottom": f"{player} drew a card from the bottom of the draw pile.",
        "draw_card": f"{player} drew a card.",
        "draw_from_discard": f"{player} took {card} from {event.get('destination', 'a discard pile')}.",
        "play_back_to_draw_pile": f"{player} played {card}; it was shuffled into the draw pile.",
        "swap_table_card": f"{player} swapped {card} for {event.get('returned_card', 'a table card')} on the table.",
        "take_from_table": (f"{player} took {card} from the table." if event.get("face_up", True)
                            else f"{player} took a face-down card from the table."),
        "table_to_discard": f"{card} was moved from the table to {event.get('destination', 'the discard pile')}.",
        "move_table_card": f"{player} moved {card} to another spot on the table.",
        "move_table_sequence": f"{player} moved a sequence starting with {card} on the table.",
        "clear_table": f"The table was cleared. {event.get('count', 0)} card(s) moved to the discard pile.",
        "discard_whole_personal_pile": f"{player} discarded {event.get('count', 0)} cards from {event.get('source', '')} pile {event.get('source_pile', 0)} to {event.get('destination', 'a discard pile')}.",
        "take_whole_personal_pile": f"{player} took {event.get('count', 0)} cards from {event.get('source', '')} pile {event.get('source_pile', 0)}.",
        "transfer_personal_pile": f"{player} moved {event.get('count', 0)} cards from {event.get('source', '')} pile {event.get('source_pile', 0)} to {target} pile {event.get('target_pile', 0)}.",
        "shared_offer_started": f"{player} opened a shared offer of {event.get('count', 0)} cards.",
        "shared_offer_chosen": f"{player} chose {card} from the shared offer.",
        "deal_cards": f"{player} dealt {event.get('count', 0)} cards to each recipient.",
        "shuffle_draw_deck": f"{player} shuffled the draw deck.",
        "recycle_discard": f"The discard pile was recycled into the draw deck ({event.get('count', 0)} cards).",
        "round_ended": "The round has ended.",
        "turn_started": f"{player}'s turn starts.",
        "turn_direction_changed": f"{player} changed the turn direction to {event.get('direction', 'forward')}.",
        "player_skipped": f"{player} skipped {target} for the next turn.",
        "turn_passed": f"{player} passed the turn to {target}.",
        "all_players_left": "All players have left the game.",
        "left_session": f"{player} left the game.",
        "returned_to_session": f"{player} returned to the game.",
        "point_confirmed": f"{player} approved the score change.",
        "point_denied": f"{player} denied the request. No point was awarded.",
        "buy_chips": f"{player} bought {amount} chips. New balance: {event.get('balance', '?')}.",
        "play_chips": f"{player} put {amount} chips into the pot. Pot: {event.get('pot', '?')}.",
        "pot_withdrawal_requested": f"{player} requested the pot for {event.get('recipient', '')}. Other players must approve.",
        "pot_withdrawal_denied": f"{player} rejected the pot withdrawal. The pot remains unchanged.",
        "pot_withdrawal_approved": f"{player} approved the pot withdrawal.",
        "pot_withdrawn": f"{amount} chips were moved from the pot to {event.get('recipient', '')}'s account.",
        "play_to_personal_pile": f"{player} played {card} to {event.get('owner', 'a player')}'s pile {event.get('pile', 0) + 1}.",
        "take_from_personal_pile": f"{player} took {card} from a personal pile.",
        "take_random_card": f"{player} took a random card from {target}.",
        "discard_random_card": f"{player} discarded {target}'s card: {card}.",
        "give_card": f"{player} gave {card} to {target}.",
        "give_cards": f"{player} gave {event.get('count', 0)} cards to {target}.",
        "steal_chips": f"{player} stole {amount} chips from {target}.",
        "peek_random_card": f"{player} looked at a random card of {target}.",
        "peek_all_cards": f"{player} looked at all cards of {target}.",
        "autosave_failed": f"Autosave failed: {event.get('error', '')}",
    }
    return messages.get(action)


class GameLog:
    @property
    def gui_log(self):
        """Legacy save/API alias; the log belongs to the core."""
        return self.game_log

    @gui_log.setter
    def gui_log(self, values):
        self.game_log = values

    def record_event(self, event):
        event = copy.deepcopy(event)
        tickets = getattr(self, "_draw_peek_tickets", None)
        if tickets:
            tickets.clear()
        getattr(self, "_draw_search_tickets", {}).clear()
        self.history.append(event)
        message = format_game_event(event)
        if message:
            self.game_log.append(message)
        from .cardexchange import expire_changed_exchange
        expire_changed_exchange(self)
        return event

    def log_action(self, player_name, action, card=None, **details):
        event = {"player": player_name, "action": action, **details}
        if card is not None:
            event["card"] = card
        return self.record_event(event)

    def ensure_initial_log(self):
        if not self.game_log and self.active_player_indices():
            self.log_action(self.players[self.current_player_index].name, "turn_started")
