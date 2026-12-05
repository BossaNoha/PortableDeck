"""Optional deck placement and manual draw-deck shuffling."""
import random
import re

class SpecialActions:
    def initialize_special_actions(self, enabled=False, draw=False, discard=False, shuffle=False, draw_multiple=False, deal=False, offer=False):
        if not isinstance(shuffle, bool):
            raise ValueError("allow_shuffle_draw_deck must be true or false")
        self.enable_special_actions = bool(enabled)
        self.allow_insert_draw_deck = bool(draw)
        self.allow_insert_discard_pile = bool(discard)
        self.allow_shuffle_draw_deck = shuffle
        if not isinstance(draw_multiple, bool):
            raise ValueError("allow_draw_multiple_cards must be true or false")
        self.allow_draw_multiple_cards = draw_multiple
        if not isinstance(deal, bool):
            raise ValueError("allow_deal_cards must be true or false")
        self.allow_deal_cards = deal
        if not isinstance(offer, bool):
            raise ValueError("allow_shared_offer must be true or false")
        self.allow_shared_offer = offer

    def deal_cards(self, count, draw_pile_id="main", recipients=None, player_counts=None):
        from .actionavailability import ActionContext, action_availability
        from .actionerrors import ActionValidationError
        available = action_availability(self, "deal_cards", ActionContext(draw_pile_id=draw_pile_id))
        if not available.allowed:
            raise ActionValidationError(available.code, available.reason)
        from .drawpiles import resolve_draw_pile
        pile = resolve_draw_pile(self, draw_pile_id)
        if type(count) is not int or count < 1:
            raise ActionValidationError("invalid_count", "Choose a positive whole number of cards per player.")
        players = self.active_player_indices()
        if self.turn_direction == -1:
            players = list(reversed(players))
        start = players.index(self.current_player_index)
        players = players[start:] + players[:start]
        if recipients is not None:
            if not self.allow_choose_deal_recipients:
                raise ActionValidationError("action_disabled", "Choosing deal recipients is disabled.")
            if (not isinstance(recipients, list) or not recipients
                    or any(type(owner) is not int or owner not in players for owner in recipients)
                    or len(set(recipients)) != len(recipients)):
                raise ActionValidationError("invalid_target", "Choose each active recipient at most once, with at least one recipient.")
            players = [owner for owner in players if owner in recipients]
        if player_counts is not None:
            if not self.allow_individual_deal_counts or not self.allow_choose_deal_recipients:
                raise ActionValidationError("action_disabled", "Individual deal counts are disabled.")
            if (not isinstance(player_counts, list) or len(player_counts) != len(self.players)
                    or any(value is not None and (type(value) is not int or value < 0) for value in player_counts)):
                raise ActionValidationError("invalid_count", "Choose one nonnegative count or null for each player.")
        counts = {owner: count if player_counts is None or player_counts[owner] is None
                  else player_counts[owner] for owner in players}
        total = sum(counts.values())
        if not total:
            raise ActionValidationError("invalid_count", "Deal at least one card in total.")
        if total > len(pile.cards):
            raise ActionValidationError("insufficient_cards", "The draw deck has too few cards for the entire deal.")
        for round_index in range(max(counts.values())):
            for player in players:
                if round_index >= counts[player]:
                    continue
                card = (self.deck if draw_pile_id == "main" else pile).draw_card()
                if card is None:
                    raise ActionValidationError("action_rejected", "The cards could not be dealt.")
                self.players[player].draw_card(card)
        details = ({"individual_counts": tuple((self.players[i].name, counts[i]) for i in players if counts[i]),
                    "total": total} if player_counts is not None else {})
        self.log_action(self.players[self.current_player_index].name, "deal_cards", count=count,
                        recipients=tuple(self.players[player].name for player in players if counts[player]),
                        draw_pile_id=draw_pile_id, **details)
        return total

    def draw_random_cards(self, count=1, draw_pile_id="main"):
        from .actionavailability import ActionContext, action_availability
        from .actionerrors import ActionValidationError
        available = action_availability(self, "draw_random_cards", ActionContext(draw_pile_id=draw_pile_id))
        if not available.allowed:
            raise ActionValidationError(available.code, available.reason)
        return self._draw_count_after_validation(count, draw_pile_id, random_pick=True)

    def draw_from_bottom(self, count=1, draw_pile_id="main"):
        from .actionavailability import ActionContext, action_availability
        from .actionerrors import ActionValidationError
        available = action_availability(self, "draw_from_bottom", ActionContext(draw_pile_id=draw_pile_id))
        if not available.allowed:
            raise ActionValidationError(available.code, available.reason)
        return self._draw_count_after_validation(count, draw_pile_id, from_bottom=True)

    def draw_cards(self, count, draw_pile_id="main"):
        from .actionavailability import ActionContext, action_availability
        from .actionerrors import ActionValidationError
        available = action_availability(self, "draw_cards", ActionContext(draw_pile_id=draw_pile_id))
        if not available.allowed:
            raise ActionValidationError(available.code, available.reason)
        return self._draw_count_after_validation(count, draw_pile_id)

    def draw_to_hand_size(self, target_size, draw_pile_id="main"):
        from .actionavailability import ActionContext, action_availability
        from .actionerrors import ActionValidationError
        available = action_availability(self, "draw_to_hand_size", ActionContext(draw_pile_id=draw_pile_id))
        if not available.allowed:
            raise ActionValidationError(available.code, available.reason)
        if type(target_size) is not int or target_size < 0:
            raise ActionValidationError("invalid_count", "Choose a nonnegative whole-number target hand size.")
        count = target_size - len(self.players[self.current_player_index].hand)
        if count <= 0:
            raise ActionValidationError("hand_target_reached", "Your hand already has at least the target number of cards.")
        return self._draw_count_after_validation(count, draw_pile_id)

    def _draw_count_after_validation(self, count, draw_pile_id, from_bottom=False, random_pick=False):
        from .actionerrors import ActionValidationError
        if type(count) is not int or count < 1:
            raise ActionValidationError("invalid_count", "Choose a positive whole number of cards.")
        from .turndrawlimit import turn_draw_limit_error
        error = turn_draw_limit_error(self, count)
        if error:
            raise error
        from .drawrecycling import draw_capacity
        if count > draw_capacity(self, draw_pile_id):
            raise ActionValidationError("insufficient_cards", "The draw deck has too few cards for this draw.")
        cards = []
        for _ in range(count):
            if random_pick:
                from .drawvariants import _draw_random_card
                card = _draw_random_card(self, draw_pile_id)
            elif from_bottom:
                from .drawvariants import _draw_bottom_card
                card = _draw_bottom_card(self, draw_pile_id)
            else:
                card = self.deal_card_to_current() if draw_pile_id == "main" else self.deal_card_to_current(draw_pile_id)
            if card is None:
                raise ActionValidationError("action_rejected", "The cards could not be drawn.")
            cards.append(card)
        return tuple(cards)

    def shuffle_draw_deck(self, draw_pile_id="main"):
        from .actionavailability import ActionContext, action_availability
        from .actionerrors import ActionValidationError
        available = action_availability(self, "shuffle_draw_deck", ActionContext(draw_pile_id=draw_pile_id))
        if not available.allowed:
            raise ActionValidationError(available.code, available.reason)
        from .drawpiles import resolve_draw_pile
        pile = resolve_draw_pile(self, draw_pile_id)
        random.shuffle(pile.cards)
        self.log_action(self.players[self.current_player_index].name, "shuffle_draw_deck", draw_pile_id=draw_pile_id)
        return len(pile.cards)

    def insert_hand_card(self, hand_index, destination, position, pile_index=0, draw_pile_id="main", *, private=False):
        if not self.enable_special_actions:
            raise ValueError("Special actions are disabled.")
        if self.current_player_index in self.left_players:
            raise ValueError("This player has left the game.")
        if self.pending_point_request is not None or self.pending_pot_withdrawal is not None:
            raise ValueError("Complete the pending confirmation first.")
        if private and (destination != "draw" or not self.allow_insert_private_draw):
            raise ValueError("Private placement is disabled.")
        if destination == "draw" and (private or self.allow_insert_draw_deck):
            from .drawpiles import resolve_draw_pile
            pile = resolve_draw_pile(self, draw_pile_id).cards
        elif destination == "discard" and self.allow_insert_discard_pile and self.enable_discard_pile:
            if not isinstance(pile_index, int) or isinstance(pile_index, bool) or not 0 <= pile_index < len(self.discard_piles):
                raise ValueError("Choose a valid discard pile.")
            pile = self.discard_piles[pile_index]
        else:
            raise ValueError("This placement is disabled.")
        limit = len(pile) + 1 if private else 10
        position_help = (f"Use 1 through {limit} from the top or -1 through -{limit} from the bottom."
                         if private else "Use 1–10 (from top), -1–-10 (from bottom), or X (outside both ten-position ranges).")
        if isinstance(position, str):
            position = position.strip()
            if position.casefold() == "x":
                position = "X"
            elif re.fullmatch(r"-?[1-9][0-9]*" if private else r"-?(?:[1-9]|10)", position):
                position = int(position)
            else:
                raise ValueError(position_help)
        if position != "X" and (not isinstance(position, int) or isinstance(position, bool)
                                or not 1 <= abs(position) <= limit):
            raise ValueError(position_help)
        if position != "X" and abs(position) > len(pile) + 1:
            raise ValueError(f"This pile only has {len(pile) + 1} available positions from either end.")
        if position == "X" and len(pile) < 20:
            raise ValueError("No middle position is available outside the first and last ten positions.")
        player = self.players[self.current_player_index]
        if not isinstance(hand_index, int) or isinstance(hand_index, bool) or not 1 <= hand_index <= len(player.hand):
            raise ValueError("Select a card in your hand first.")
        top_offset = (random.randrange(10, len(pile) - 9) if position == "X" else
                      position - 1 if position > 0 else len(pile) + position + 1)
        offset = top_offset if destination == "draw" else len(pile) - top_offset
        card = player.play_card(hand_index)
        pile.insert(offset, card)
        if private:
            self.log_action(player.name, "insert_private_draw")
            return True
        self.record_event({"player": player.name, "action": "insert_hand_card", "card": card,
                             "destination": destination, "position": position, "pile_index": pile_index,
                             **({"draw_pile_id": draw_pile_id} if destination == "draw" else {})})
        return card
