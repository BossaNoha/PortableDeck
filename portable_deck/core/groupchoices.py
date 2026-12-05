"""Sealed group choices and public reveal for local hotseat play."""
import copy
from random import SystemRandom

from .actionerrors import ActionValidationError
from .drawpiles import resolve_draw_pile
from .selectionsnapshot import invalidate_hand_snapshot


def require(condition, code, message):
    if not condition:
        raise ActionValidationError(code, message)


def open_round(game, size=1):
    require(game.group_round is None, "group_round_pending", "Close the current group round first.")
    require(type(size) is int and size >= 1, "invalid_group_size", "Choose a positive response size.")
    players = game.active_player_indices()
    require(len(players) >= 2, "not_enough_players", "At least two active players are needed.")
    require(all(game.can_view_hand(owner, owner)
                and not any(game.can_view_hand(viewer, owner) for viewer in players if viewer != owner)
                for owner in players), "non_private_hand", "Submissions require owner-only hands.")
    game.group_round = {"mode": "anonymous submissions", "players": players, "size": size,
                        "entries": [], "revealed": False, "winner": None}
    game.log_action("", "group_open", mode=game.group_round["mode"], count=len(players))


def require_round(game, revealed=False):
    state = game.group_round
    require(state is not None and state["revealed"] == revealed, "group_round_stage",
            "Reveal the group choices first." if revealed else "An unrevealed group round is required.")
    return state


def submit_cards(game, indices):
    state = require_round(game)
    author = game.current_player_index
    require(author in state["players"] and all(entry["author"] != author for entry in state["entries"]),
            "already_submitted", "Only eligible players who have not submitted may submit.")
    player = game.players[author]
    require(isinstance(indices, (list, tuple)) and len(indices) == state["size"]
            and all(type(index) is int and 0 <= index < len(player.hand) for index in indices)
            and len(set(indices)) == len(indices),
            "invalid_submission", f"Choose {state['size']} distinct cards from your hand.")
    require(not player.revealed_indices.intersection(indices), "public_card",
            "Only unrevealed cards can be submitted anonymously.")
    cards = [player.hand[index] for index in indices]
    for index in sorted(indices, reverse=True):
        player.play_card(index + 1)
    invalidate_hand_snapshot(game, author)
    state["entries"].append({"author": author, "cards": cards})
    game.log_action("", "group_submit", count=len(state["entries"]))


def reveal_round(game):
    state = require_round(game)
    authors = {entry["author"] for entry in state["entries"]}
    remaining = set(state["players"]).intersection(game.active_player_indices()) - authors
    require(not remaining and bool(authors), "missing_submissions", "Every eligible player must submit before reveal.")
    SystemRandom().shuffle(state["entries"])
    state["revealed"] = True
    game.log_action("", "group_reveal", choices=[entry["cards"].copy() for entry in state["entries"]])


def choose_winner(game, response):
    state = require_round(game, revealed=True)
    require(state.get("winner") is None, "winner_already_chosen", "The winning response is already recorded.")
    require(type(response) is int and 0 <= response < len(state["entries"]),
            "invalid_response", "Choose a revealed response number.")
    state["winner"] = response
    author = game.players[state["entries"][response]["author"]].name
    game.log_action("", "group_winner", response=response + 1, author=author)


def close_round(game, draw_pile_id="main"):
    state = require_round(game, revealed=True)
    require(any(info.id == draw_pile_id and info.owner is None for info in game.draw_piles.view()),
            "invalid_draw_pile", "Choose a shared draw pile for the used cards.")
    pile = resolve_draw_pile(game, draw_pile_id)
    pile.cards.extend(card for entry in state["entries"] for card in entry["cards"])
    SystemRandom().shuffle(pile.cards)
    game.group_round = None
    game.log_action("", "group_close")


def restore_round(state, player_count):
    if state is None:
        return None
    def player(index):
        return type(index) is int and 0 <= index < player_count
    if (not isinstance(state, dict) or state.get("mode") != "anonymous submissions"
            or type(state.get("size")) is not int or state["size"] < 1 or type(state.get("revealed")) is not bool
            or not isinstance(state.get("players"), list) or not all(map(player, state["players"]))
            or len(set(state["players"])) != len(state["players"])
            or not isinstance(state.get("entries"), list)
            or any(not isinstance(entry, dict) or not player(entry.get("author"))
                   or entry["author"] not in state["players"] or not isinstance(entry.get("cards"), list)
                   or len(entry["cards"]) != state["size"]
                   or not all(isinstance(card, str) for card in entry["cards"]) for entry in state["entries"])
            or len({entry["author"] for entry in state["entries"]}) != len(state["entries"])):
        raise ValueError("Invalid saved group round.")
    winner = state.get("winner")
    if winner is not None and (not state["revealed"] or type(winner) is not int
                               or not 0 <= winner < len(state["entries"])):
        raise ValueError("Invalid saved winning response.")
    return copy.deepcopy(state)


GROUP_ACTIONS = {
    "group_open": open_round,
    "group_submit": submit_cards,
    "group_reveal": reveal_round,
    "group_close": close_round,
    "group_winner": choose_winner,
}


def execute_group_action(session, action, **parameters):
    from .session import ActionResult

    game = session.game
    if game.current_player_index not in game.active_player_indices():
        return ActionResult(False, message="An active player is required.", code="no_active_players")
    log_start = len(game.game_log)

    try:
        session.run(GROUP_ACTIONS[action], game, record_undo=False, **parameters)
    except ActionValidationError as error:
        return ActionResult(False, message=str(error), code=error.code)
    messages = tuple(game.game_log[log_start:])
    return ActionResult(True, changed=True, message=messages[-1], messages=messages,
                        checkpoint_error=session.last_checkpoint_error)
