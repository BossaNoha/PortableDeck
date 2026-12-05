"""Personal table piles, access checks and card ordering."""


PILE_VISIBILITY = ("public", "private", "hidden", "top")


def pile_visibility(config):
    value = config.get("visibility", "public")
    if value not in PILE_VISIBILITY:
        raise ValueError("Invalid personal pile visibility.")
    return value


class PersonalPileActions:
    def personal_card_visible(self, owner, pile, index, viewer):
        rule = self.personal_pile_settings[owner][pile]
        slot = self.personal_slot_rule(owner, pile, index)
        visibility = slot.get("visibility", rule.get("visibility", "public"))
        viewers = slot.get("viewers", rule.get("viewers"))
        if viewers is not None:
            return (viewer in viewers and viewer not in self.left_players and visibility != "hidden"
                    and (visibility != "top" or index == len(self.personal_piles[owner][pile]) - 1))
        return (visibility == "public"
                or visibility == "private" and viewer == owner and viewer not in self.left_players
                or visibility == "top" and index == len(self.personal_piles[owner][pile]) - 1)

    def visible_personal_cards(self, owner, pile, viewer):
        return tuple(card if self.personal_card_visible(owner, pile, index, viewer) else None
                     for index, card in enumerate(self.personal_piles[owner][pile]))

    def public_personal_card(self, owner, pile, card):
        rule = self.personal_pile_settings[owner][pile]
        return card if (rule.get("visibility", "public") == "public" and not rule.get("slots")
                        and "viewers" not in rule) else None

    def personal_pile_name(self, owner, pile):
        return self.personal_pile_settings[owner][pile].get("name") or f"Pile {pile + 1}"

    def require_personal_insert_access(self, owner, pile, count=1):
        rule = self.personal_pile_settings[owner][pile]
        size = len(self.personal_piles[owner][pile])
        start = 0 if rule["ordered"] and (rule["order_by"] == "size" or rule["new_card"] == "bottom") else size
        self.require_personal_slot_access(owner, pile, range(start, size + count))

    def validate_pile_viewers(self, config):
        if "viewers" in config:
            viewers = config["viewers"]
            if not isinstance(viewers, list) or any(type(i) is not int or not 0 <= i < len(self.players) for i in viewers):
                raise ValueError("Personal pile viewers must be valid zero-based seat indices.")
            return sorted(set(viewers))
        return None

    def personal_slot_rule(self, owner, pile, index):
        slots = self.personal_pile_settings[owner][pile].get("slots", ())
        return slots[index] if index < len(slots) else {}

    def require_personal_slot_access(self, owner, pile, indices, viewer=None):
        from .actionerrors import ActionValidationError
        viewer = self.current_player_index if viewer is None else viewer
        if not self.can_access_personal_pile(owner, pile, viewer) or any(
                self.personal_slot_rule(owner, pile, index).get("access") == "none"
                or self.personal_slot_rule(owner, pile, index).get("access") == "owner" and viewer != owner
                for index in indices):
            raise ActionValidationError("access_denied", "You need permission to manipulate these slots.")

    def discard_whole_personal_pile(self, owner, pile, discard_pile_index=0, personal=False):
        from .actionavailability import action_availability
        from .actionerrors import ActionValidationError
        from .discardvalidation import discard_destination
        available = action_availability(self, "discard_whole_personal_pile")
        if not available.allowed:
            raise ActionValidationError(available.code, available.reason)
        if (type(owner) is not int or type(pile) is not int or not 0 <= owner < len(self.players)
                or not 0 <= pile < len(self.personal_piles[owner])):
            raise ActionValidationError("invalid_pile", "Choose a valid personal pile.")
        if not self.can_access_personal_pile(owner, pile):
            raise ActionValidationError("access_denied", "You do not have access to this pile.")
        source = self.personal_piles[owner][pile]
        if not source:
            raise ActionValidationError("empty_pile", "The source pile is empty.")
        target = discard_destination(self, discard_pile_index, personal)
        if target is None:
            raise ActionValidationError("invalid_pile", "Choose a valid discard destination.")
        self.require_personal_slot_access(owner, pile, range(len(source)))
        count = len(source)
        target.extend(source)
        source.clear()
        destination = (f"{self.players[self.current_player_index].name}'s discard {discard_pile_index + 1}"
                       if personal else f"Shared discard {discard_pile_index + 1}")
        self.log_action(self.players[self.current_player_index].name, "discard_whole_personal_pile",
                        count=count, source=self.players[owner].name, source_pile=pile + 1, destination=destination)
        return count

    def take_whole_personal_pile(self, owner, pile):
        from .actionavailability import action_availability
        from .actionerrors import ActionValidationError
        available = action_availability(self, "take_whole_personal_pile")
        if not available.allowed:
            raise ActionValidationError(available.code, available.reason)
        if (type(owner) is not int or type(pile) is not int or not 0 <= owner < len(self.players)
                or not 0 <= pile < len(self.personal_piles[owner])):
            raise ActionValidationError("invalid_pile", "Choose a valid personal pile.")
        if not self.can_access_personal_pile(owner, pile):
            raise ActionValidationError("access_denied", "You do not have access to this pile.")
        cards = self.personal_piles[owner][pile]
        if not cards:
            raise ActionValidationError("empty_pile", "The source pile is empty.")
        self.require_personal_slot_access(owner, pile, range(len(cards)))
        count = len(cards)
        self.players[self.current_player_index].hand.extend(cards)
        cards.clear()
        self.log_action(self.players[self.current_player_index].name, "take_whole_personal_pile",
                        count=count, source=self.players[owner].name, source_pile=pile + 1)
        return count

    def initialize_personal_piles(self, enabled=False, count=1, configurations=None, unequal=False, counts=None, team_access=False, dealer_access=False):
        if not isinstance(count, int) or isinstance(count, bool) or not 1 <= count <= 20:
            raise ValueError("Personal pile count must be between 1 and 20.")
        self.enable_team_pile_access = bool(team_access)
        self.enable_dealer_pile_access = bool(dealer_access)
        self.enable_personal_piles = bool(enabled)
        self.personal_pile_count = count
        self.unequal_personal_piles = bool(unequal)
        self.personal_pile_counts = list(counts) if unequal and counts is not None else [count] * len(self.players)
        if (len(self.personal_pile_counts) != len(self.players)
                or any(not isinstance(value, int) or isinstance(value, bool) or not 0 <= value <= 20
                       for value in self.personal_pile_counts)):
            raise ValueError("Provide a personal pile count between 0 and 20 for each player.")
        self.personal_pile_settings = []
        configurations = configurations or []
        if not isinstance(configurations, list) or any(not isinstance(group, list) for group in configurations):
            raise ValueError("Personal pile settings must be grouped by player.")
        for owner in range(len(self.players)):
            group = []
            for pile in range(self.personal_pile_counts[owner]):
                config = (configurations[owner][pile] if owner < len(configurations)
                          and pile < len(configurations[owner]) else {})
                if not isinstance(config, dict):
                    raise ValueError("Each personal pile must have its own settings object.")
                rule = {"access": config.get("access", "owner"), "ordered": bool(config.get("ordered", False)),
                        "order_by": config.get("order_by", "time"), "new_card": config.get("new_card", "top"),
                        "size_order": config.get("size_order", "up")}
                if rule["access"] not in {"none", "everyone", "team", "owner", "team_dealer", "dealer_only", "owner_dealer", "everyone_but_owner", "team_but_member"} or rule["order_by"] not in {"time", "size"} or rule["new_card"] not in {"top", "bottom"} or rule["size_order"] not in {"up", "down"}:
                    raise ValueError("Invalid personal pile settings.")
                visibility = pile_visibility(config)
                if "visibility" in config:
                    rule["visibility"] = visibility
                if "name" in config:
                    if not isinstance(config["name"], str):
                        raise ValueError("A personal pile name must be text.")
                    if config["name"].strip():
                        rule["name"] = config["name"].strip()
                viewers = self.validate_pile_viewers(config)
                if viewers is not None:
                    rule["viewers"] = viewers
                if "slots" in config:
                    slots = config["slots"]
                    if not isinstance(slots, list) or any(
                            not isinstance(slot, dict) or set(slot) - {"access", "visibility", "viewers"}
                            or slot.get("access", "inherit") not in ("inherit", "owner", "none")
                            for slot in slots):
                        raise ValueError("Invalid personal pile slot permissions.")
                    rule["slots"] = [dict(slot) for slot in slots]
                    for slot in rule["slots"]:
                        pile_visibility(slot)
                        viewers = self.validate_pile_viewers(slot)
                        if viewers is not None:
                            slot["viewers"] = viewers
                group.append(rule)
            self.personal_pile_settings.append(group)
        self.personal_piles = [[[] for _ in range(amount)] for amount in self.personal_pile_counts]

    def can_access_personal_pile(self, owner, pile, viewer=None):
        viewer = self.current_player_index if viewer is None else viewer
        if (any(not isinstance(index, int) or isinstance(index, bool) for index in (owner, pile, viewer))
                or not 0 <= owner < len(self.players) or not 0 <= viewer < len(self.players)):
            return False
        if viewer in self.left_players or not self.enable_personal_piles or not self.enable_table:
            return False
        if not 0 <= pile < self.personal_pile_counts[owner]:
            return False
        access = self.personal_pile_settings[owner][pile]["access"]
        if access == "none":
            return False
        if access == "everyone_but_owner":
            return viewer != owner
        if access == "team_but_member":
            return bool(viewer != owner and self.enable_team_pile_access
                        and self.enable_roles_teams and self.enable_teams
                        and self.player_teams[owner] is not None
                        and self.player_teams[owner] == self.player_teams[viewer])
        dealer = self.player_is_dealer(viewer)
        if access == "dealer_only":
            return dealer
        if owner == viewer or access == "everyone":
            return True
        if dealer and (access in {"team_dealer", "owner_dealer"} or self.enable_dealer_pile_access):
            return True
        return bool(access in {"team", "team_dealer"} and self.enable_team_pile_access
                    and self.enable_roles_teams and self.enable_teams
                    and self.player_teams[owner] is not None
                    and self.player_teams[owner] == self.player_teams[viewer])

    @staticmethod
    def personal_card_sort_key(card):
        rank, _, symbol = card.rpartition(" of ")
        faces = {"j": 11, "jack": 11, "knight": 11, "q": 12, "queen": 12,
                 "k": 13, "king": 13, "a": 14, "ace": 14}
        try:
            return 0, float(rank), symbol
        except ValueError:
            if rank.casefold() in faces:
                return 0, faces[rank.casefold()], symbol
            return 1, rank.casefold(), symbol

    def play_to_personal_pile(self, hand_index, owner, pile):
        if not self.can_access_personal_pile(owner, pile):
            return None
        from .turnplaylimit import require_turn_plays
        require_turn_plays(self)
        self.require_personal_insert_access(owner, pile)
        card = self.players[self.current_player_index].play_card(hand_index)
        if card is None:
            return None
        self.cards_played_this_turn += 1
        self._insert_personal_pile_card(owner, pile, card)
        self.log_action(self.players[self.current_player_index].name, "play_to_personal_pile", self.public_personal_card(owner, pile, card), owner=self.players[owner].name, pile=pile)
        return card

    def _insert_personal_pile_card(self, owner, pile, card):
        cards = self.personal_piles[owner][pile]
        rule = self.personal_pile_settings[owner][pile]
        if rule["ordered"] and rule["order_by"] == "time" and rule["new_card"] == "bottom":
            cards.insert(0, card)
        else:
            cards.append(card)
        if rule["ordered"] and rule["order_by"] == "size":
            cards.sort(key=self.personal_card_sort_key, reverse=rule["size_order"] == "down")

    def take_from_personal_pile(self, owner, pile):
        if not self.can_access_personal_pile(owner, pile) or not self.personal_piles[owner][pile]:
            return None
        self.require_personal_slot_access(owner, pile, (len(self.personal_piles[owner][pile]) - 1,))
        card = self.personal_piles[owner][pile].pop()
        self.players[self.current_player_index].draw_card(card)
        self.log_action(self.players[self.current_player_index].name, "take_from_personal_pile", self.public_personal_card(owner, pile, card))
        return card
