"""Undo snapshots and restoration for the Game model."""
import copy
from .player import Player

class GameUndoActions:

    def capture_undo_state(self):
        """Return the mutable game state needed to reverse one action."""
        return {
            "left_players": list(self.left_players),
            "score_alerts_seen": copy.deepcopy(self.score_alerts_seen),
            "team_scores": self.team_scores.copy(),
            "secret_role_assignments": self.secret_role_assignments.copy(),
            "named_resources": copy.deepcopy(self.named_resources),
            "token_bags": copy.deepcopy(self.token_bags),
            "card_states": copy.deepcopy(self.card_states),
            "reaction_turn": copy.deepcopy(self.reaction_turn),
            "group_round": copy.deepcopy(self.group_round),
            "secret_archive": self.secret_archive.copy(),
            "personal_piles": copy.deepcopy(self.personal_piles),
            "remaining_deck": copy.deepcopy(self.deck.flat_deck),
            "draw_piles": self.draw_piles.snapshot(),
            "players": [
                {"name": player.name, "revealed_indices": sorted(player.revealed_indices), "hand": copy.deepcopy(player.hand)}
                for player in self.players
            ],
            "discard_pile": copy.deepcopy(self.discard_pile),
            "discard_piles": copy.deepcopy(self.discard_piles),
            "personal_discard_piles": copy.deepcopy(self.personal_discard_piles),
            "table_cards": copy.deepcopy(self.table_cards),
            "current_player_index": self.current_player_index,
            "round_start_player_index": self.round_start_player_index,
            "turn_direction": self.turn_direction,
            "pending_card_exchange": copy.deepcopy(self.pending_card_exchange),
            "pending_shared_offer": copy.deepcopy(self.pending_shared_offer),
            "history": copy.deepcopy(self.history),
            "cards_drawn_this_turn": self.cards_drawn_this_turn,
            "cards_played_this_turn": self.cards_played_this_turn,
            "discard_draws_this_turn": self.discard_draws_this_turn,
            "scores": copy.deepcopy(self.scores),
            "pending_point_request": copy.deepcopy(self.pending_point_request),
            "game_log": copy.deepcopy(self.game_log),
            "chip_balances": copy.deepcopy(self.chip_balances),
            "chip_pot": self.chip_pot,
            "pending_pot_withdrawal": copy.deepcopy(self.pending_pot_withdrawal),
        }

    def undo_last_action(self):
        """Restore the state from immediately before the most recent action."""
        if not self.enable_undo or not self.undo_stack:
            return False
        state = self.undo_stack.pop()
        tickets = getattr(self, "_draw_peek_tickets", None)
        if tickets and (self.history != state["history"] or self.deck.flat_deck != state["remaining_deck"]
                        or ("draw_piles" in state and self.draw_piles.snapshot() != state["draw_piles"])
                        or self.current_player_index != state["current_player_index"]):
            tickets.clear()
        tickets = getattr(self, "_draw_search_tickets", None)
        if tickets and (self.history != state["history"] or self.deck.flat_deck != state["remaining_deck"]
                        or ("draw_piles" in state and self.draw_piles.snapshot() != state["draw_piles"])
                        or self.current_player_index != state["current_player_index"]):
            tickets.clear()
        self.left_players = list(state.get("left_players", []))
        self.score_alerts_seen = copy.deepcopy(state.get("score_alerts_seen", self.score_alerts_seen))
        self.team_scores = state.get("team_scores", self.team_scores).copy()
        self.secret_role_assignments = state.get("secret_role_assignments", self.secret_role_assignments).copy()
        self.named_resources = copy.deepcopy(state.get("named_resources", {}))
        self.token_bags = copy.deepcopy(state.get("token_bags", {}))
        self.card_states = copy.deepcopy(state.get("card_states", {}))
        self.reaction_turn = copy.deepcopy(state.get("reaction_turn", None))
        self.group_round = copy.deepcopy(state.get("group_round"))
        self.secret_archive = state.get("secret_archive", []).copy()
        self.personal_piles = copy.deepcopy(state.get("personal_piles", self.personal_piles))
        self.deck.flat_deck = copy.deepcopy(state["remaining_deck"])
        previous_players = self.players
        self.players = []
        for saved_player in state["players"]:
            player = Player(saved_player["name"])
            player.revealed_indices = set(saved_player.get("revealed_indices", []))
            player.hand = copy.deepcopy(saved_player["hand"])
            self.players.append(player)
            owner = len(self.players) - 1
            if (owner >= len(previous_players) or player.hand != previous_players[owner].hand
                    or player.revealed_indices != previous_players[owner].revealed_indices):
                from .selectionsnapshot import invalidate_hand_snapshot
                invalidate_hand_snapshot(self, owner)
        from .drawpiles import DrawPiles
        self.draw_piles = DrawPiles(self.deck.draw_pile, len(self.players))
        if "draw_piles" in state:
            self.draw_piles.restore(state["draw_piles"])
        self.discard_piles = copy.deepcopy(state.get("discard_piles", [state["discard_pile"]]))
        self.personal_discard_piles = copy.deepcopy(state.get(
            "personal_discard_piles",
            [[] for _ in self.players],
        ))
        self.ensure_discard_pile_state()
        self.table_cards = copy.deepcopy(state["table_cards"])
        self.normalize_table_positions()
        self.current_player_index = state["current_player_index"]
        self.round_start_player_index = state.get("round_start_player_index", self.round_start_player_index)
        self.turn_direction = state.get("turn_direction", 1)
        self.pending_card_exchange = copy.deepcopy(state.get("pending_card_exchange"))
        self.pending_shared_offer = copy.deepcopy(state.get("pending_shared_offer"))
        self.history = copy.deepcopy(state["history"])
        self.cards_drawn_this_turn = state["cards_drawn_this_turn"]
        self.cards_played_this_turn = state.get("cards_played_this_turn", 0)
        self.discard_draws_this_turn = state.get("discard_draws_this_turn", 0)
        self.scores = copy.deepcopy(state["scores"])
        self.pending_point_request = copy.deepcopy(state["pending_point_request"])
        self.game_log = copy.deepcopy(state.get("game_log", state.get("gui_log", [])))
        self.chip_balances = copy.deepcopy(state.get("chip_balances", [0 for _ in self.players]))
        self.chip_pot = state.get("chip_pot", 0)
        self.pending_pot_withdrawal = copy.deepcopy(state.get("pending_pot_withdrawal"))
        return True

