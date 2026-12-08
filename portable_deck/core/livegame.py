"""Shared state for a live game with independent player hands."""
from .gamelog import format_game_event
from .player import Player


class LiveGame:
    def __init__(self, deck, names, hand_size, slots):
        if len(names) < 2 or any(not name.strip() for name in names) or len(set(names)) != len(names):
            raise ValueError("Supply at least two distinct player names.")
        if not 1 <= hand_size or hand_size * len(names) > len(deck.flat_deck):
            raise ValueError("The deck cannot supply the requested starting hands.")
        if not 1 <= slots <= 100:
            raise ValueError("Choose between 1 and 100 table slots.")
        self.deck = deck
        self.players = [Player(name) for name in names]
        self.slots = [[] for _ in range(slots)]
        self.hand_versions = [0] * len(names)
        self.slot_versions = [0] * slots
        self.log = []
        deck.shuffle()
        for player in self.players:
            for _ in range(hand_size):
                player.draw_card(deck.draw_card())

    def view(self, seat):
        player = self.players[seat]
        return {
            "player": player.name,
            "hand": list(map(str, player.hand)),
            "hand_version": self.hand_versions[seat],
            "slot_versions": list(self.slot_versions),
            "players": [{"name": other.name, "cards": len(other.hand)} for other in self.players],
            "slots": [[str(card) for card in pile] for pile in self.slots],
            "deck_count": len(self.deck.flat_deck),
            "log": self.log[-100:],
        }

    def event(self, player, action, **details):
        self.log.append(format_game_event({"player": player.name, "action": action, **details}))

    def execute(self, seat, command, args):
        player = self.players[seat]
        if command == "show" and not args:
            return
        if command == "draw" and not args:
            card = self.deck.draw_card()
            if card is None:
                raise ValueError("The draw pile is empty.")
            player.draw_card(card)
            self.hand_versions[seat] += 1
            self.event(player, "table_operation", message="Drew a card.")
            return
        if command == "play" and len(args) == 4:
            index, slot, hand_version, slot_version = map(int, args)
            if not 1 <= slot <= len(self.slots):
                raise ValueError("Choose an existing table slot.")
            if hand_version != self.hand_versions[seat]:
                raise ValueError("Your hand changed. Select the card again.")
            if slot_version != self.slot_versions[slot - 1]:
                raise ValueError("That slot changed before your play. Check the current table.")
            card = player.play_card(index)
            if card is None:
                raise ValueError("Choose a card from your hand.")
            self.slots[slot - 1].append(card)
            self.hand_versions[seat] += 1
            self.slot_versions[slot - 1] += 1
            self.event(player, "table_operation", message=f"Played {card} to slot {slot}.")
            return
        raise ValueError("Commands: show, draw, play CARD SLOT HAND_VERSION SLOT_VERSION.")
