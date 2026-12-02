"""Table placement and table-card operations for the Game model."""

import random
from .tableplacement import TablePlacementActions
from .discardvalidation import discard_destination

class GameTableActions(TablePlacementActions):

    def flip_table_card(self, index):
        if not self.can_flip_table_cards() or not self._valid_table_card_index(index):
            return None
        entry = self.table_cards[index]
        entry["face_up"] = not entry.get("face_up", True)
        self.log_action(self.players[self.current_player_index].name, "flip_table_card", entry["card"] if entry["face_up"] else None, face_up=entry["face_up"])
        return entry["card"]

    def recycle_discard_into_deck(self, draw_pile_id="main"):
        from .actionavailability import ActionContext, action_availability
        from .drawpiles import resolve_draw_pile
        from .drawrecycling import recycling_sources, retained_discard_count
        if not action_availability(self, "recycle_discard", ActionContext(draw_pile_id=draw_pile_id)).allowed:
            return 0
        target = resolve_draw_pile(self, draw_pile_id)
        sources = recycling_sources(self, draw_pile_id)
        retained = retained_discard_count(self, draw_pile_id)
        count = 0
        for _, pile in sources:
            movable = max(0, len(pile) - retained)
            target.cards.extend(pile[:movable])
            del pile[:movable]
            count += movable
        random.shuffle(target.cards)
        self.log_action(self.players[self.current_player_index].name, "recycle_discard", count=count,
                        **({"draw_pile_id": draw_pile_id, "source": sources[0][0]} if self.enable_linked_recycling else {}))
        return count

    def swap_with_table(self, hand_index, table_index):
        if (
            not self.allow_positioned_play
            or self.occupied_slot_action != "swap"
            or not self._valid_table_card_index(table_index)
        ):
            return None
        player = self.players[self.current_player_index]
        from .turnplaylimit import require_turn_plays
        require_turn_plays(self)
        replacement = player.play_card(hand_index)
        if replacement is None:
            return None
        self.cards_played_this_turn += 1
        table_entry = self.table_cards[table_index]
        returned_card = table_entry["card"]
        table_entry["card"] = replacement
        table_entry["player"] = player.name
        player.draw_card(returned_card)
        face_up = table_entry.get("face_up", True)
        self.log_action(player.name, "swap_table_card", replacement if face_up else None,
                        **({"returned_card": returned_card} if face_up else {}))
        return replacement, returned_card

    def take_from_table(self, index):
        if not self.allow_take_from_table or not self._valid_table_card_index(index):
            return None
        entry = self.table_cards.pop(index)
        if self.allow_positioned_play or self.allow_move_cards_on_table or self.allow_play_in_front_of_players:
            self._compact_main_line()
        card = entry["card"]
        player = self.players[self.current_player_index]
        player.draw_card(card)
        face_up = entry.get("face_up", True)
        self.log_action(player.name, "take_from_table", card if face_up else None, face_up=face_up)
        return card

    def move_table_card_to_discard(self, index, pile_index=0, personal=False):
        if (
            not self.allow_move_table_card_to_discard
            or not self._valid_table_card_index(index)
        ):
            return None
        destination = discard_destination(self, pile_index, personal)
        if destination is None:
            return None
        entry = self.table_cards.pop(index)
        if self.allow_positioned_play or self.allow_move_cards_on_table or self.allow_play_in_front_of_players:
            self._compact_main_line()
        card = entry["card"]
        destination.append(card)
        name = f"{self.players[self.current_player_index].name}'s discard {pile_index + 1}" if personal else f"Shared discard {pile_index + 1}"
        self.log_action(self.players[self.current_player_index].name, "table_to_discard", card, destination=name)
        return card

    def clear_table(self, automatic=False):
        if automatic:
            if not self.clear_table_on_round_end:
                return 0
        elif not self.allow_manual_table_cleanup:
            return 0
        count = len(self.table_cards)
        if count:
            self.discard_pile.extend(entry["card"] for entry in self.table_cards)
            self.table_cards.clear()
            self.record_event({
                "player": self.players[self.current_player_index].name,
                "action": "clear_table",
                "count": count,
            })
        return count

