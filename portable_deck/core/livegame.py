"""Shared state for a live game with independent player hands."""
import math
import time

from .gamelog import format_game_event
from .player import Player


class LiveGame:
    def __init__(self, deck, names, hand_size, slots, *, clock=time.monotonic):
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
        self.claims = {}
        self.penalties = [0] * len(names)
        self.log = []
        self.clock = clock
        self.phase = "waiting"
        self.deadline = None
        self.remaining = None
        deck.shuffle()
        for player in self.players:
            for _ in range(hand_size):
                player.draw_card(deck.draw_card())

    def expire(self, now):
        if self.phase == "running" and self.deadline is not None and now >= self.deadline:
            self.phase = "expired"
            self.deadline = None
            self.remaining = 0
            self.event(self.players[0], "table_operation", message="The play window expired.")

    def view(self, seat):
        now = self.clock()
        self.expire(now)
        remaining = self.remaining if self.deadline is None else self.deadline - now
        player = self.players[seat]
        return {
            "player": player.name,
            "host": seat == 0,
            "timing": {"phase": self.phase, "seconds_left": None if remaining is None
                       else math.ceil(max(0, remaining))},
            "hand": list(map(str, player.hand)),
            "hand_version": self.hand_versions[seat],
            "slot_versions": list(self.slot_versions),
            "players": [{"name": other.name, "cards": len(other.hand)} for other in self.players],
            "slots": [[str(card) for card in pile] for pile in self.slots],
            "claims": {str(slot): {"player": self.players[seat].name, "status": status}
                       for slot, (seat, status) in self.claims.items()},
            "penalties": dict(zip((other.name for other in self.players), self.penalties)),
            "deck_count": len(self.deck.flat_deck),
            "log": self.log[-100:],
        }

    def event(self, player, action, **details):
        self.log.append(format_game_event({"player": player.name, "action": action, **details}))

    def control_clock(self, seat, command, args, now):
        if seat != 0:
            raise ValueError("Only the first seat can control the clock.")
        if command == "start" and len(args) <= 1 and self.phase in {"waiting", "expired"}:
            seconds = int(args[0]) if args else None
            if seconds is not None and not 1 <= seconds <= 86400:
                raise ValueError("Choose a duration between 1 and 86400 seconds.")
            self.phase = "running"
            self.remaining = seconds
            self.deadline = now + seconds if seconds is not None else None
            detail = f" for {seconds} seconds" if seconds is not None else ""
            message = f"Started the play window{detail}."
        elif command == "pause" and not args and self.phase == "running":
            self.remaining = None if self.deadline is None else self.deadline - now
            self.deadline = None
            self.phase = "paused"
            message = "Paused the play window."
        elif command == "resume" and not args and self.phase == "paused":
            self.deadline = None if self.remaining is None else now + self.remaining
            self.phase = "running"
            message = "Resumed the play window."
        else:
            raise ValueError("Use start [SECONDS] while waiting or expired, pause while running, or resume while paused.")
        self.event(self.players[seat], "table_operation", message=message)

    def check_slot(self, slot, version):
        if not 1 <= slot <= len(self.slots):
            raise ValueError("Choose an existing table slot.")
        if version != self.slot_versions[slot - 1]:
            raise ValueError("That slot changed before your action. Check the current table.")

    def claim(self, seat, slot, version):
        self.check_slot(slot, version)
        if not self.slots[slot - 1]:
            raise ValueError("Choose a slot with a card to claim.")
        if slot in self.claims:
            raise ValueError("This card already has a claim.")
        self.claims[slot] = (seat, "pending")
        self.slot_versions[slot - 1] += 1
        self.event(self.players[seat], "table_operation", message=f"Claimed slot {slot} first.")

    def judge(self, seat, slot, version, verdict):
        if seat != 0:
            raise ValueError("Only the first seat can judge a claim.")
        self.check_slot(slot, version)
        claimant, status = self.claims.get(slot, (None, None))
        if status != "pending" or verdict not in {"accept", "reject"}:
            raise ValueError("Choose a pending claim and accept or reject it.")
        self.slot_versions[slot - 1] += 1
        name = self.players[claimant].name
        if verdict == "accept":
            self.claims[slot] = (claimant, "accepted")
            message = f"Accepted {name}'s claim on slot {slot}."
        else:
            del self.claims[slot]
            self.penalties[claimant] += 1
            message = f"Rejected {name}'s claim on slot {slot}. {name} received 1 penalty point."
        self.event(self.players[seat], "table_operation", message=message)

    def execute(self, seat, command, args):
        now = self.clock()
        self.expire(now)
        player = self.players[seat]
        if command == "show" and not args:
            return
        if command in {"start", "pause", "resume"}:
            self.control_clock(seat, command, args, now)
            return
        if command == "judge" and len(args) == 3:
            self.judge(seat, int(args[0]), int(args[1]), args[2])
            return
        if self.phase != "running":
            raise ValueError(f"The play window is {self.phase}.")
        if command == "claim" and len(args) == 2:
            self.claim(seat, *map(int, args))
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
            self.check_slot(slot, slot_version)
            if hand_version != self.hand_versions[seat]:
                raise ValueError("Your hand changed. Select the card again.")
            if self.claims.get(slot, (None, None))[1] == "pending":
                raise ValueError("Resolve the pending claim before playing to this slot.")
            card = player.play_card(index)
            if card is None:
                raise ValueError("Choose a card from your hand.")
            self.claims.pop(slot, None)
            self.slots[slot - 1].append(card)
            self.hand_versions[seat] += 1
            self.slot_versions[slot - 1] += 1
            self.event(player, "table_operation", message=f"Played {card} to slot {slot}.")
            return
        raise ValueError("Commands: show, draw, play CARD SLOT HAND_VERSION SLOT_VERSION, "
                         "start [SECONDS], pause, resume, claim SLOT SLOT_VERSION, "
                         "judge SLOT SLOT_VERSION accept|reject.")
