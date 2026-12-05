"""Sealed group choices and public reveal for local hotseat play."""
import copy
from collections import Counter
from random import SystemRandom

from .actionerrors import ActionValidationError
from .drawpiles import resolve_draw_pile
from .selectionsnapshot import invalidate_hand_snapshot
from .turnplaylimit import require_turn_plays


def require(condition, code, message):
    if not condition:
        raise ActionValidationError(code, message)


BALLOT_KINDS = ("number", "player", "yes-no")


def open_round(game, size=1, mode="anonymous", ballot_kind=None, disclosure=None):
    require(game.group_round is None, "group_round_pending", "Close the current group round first.")
    require(type(size) is int and size >= 1, "invalid_group_size", "Choose a positive response size.")
    require(mode in ("anonymous", "ballot", "table", "phase"), "invalid_group_mode", "Choose a supported round type.")
    if mode == "ballot":
        require(ballot_kind in BALLOT_KINDS and disclosure in ("summary", "named"),
                "invalid_ballot", "Choose number, player or yes-no, followed by summary or named.")
    players = game.active_player_indices()
    require(len(players) >= 2, "not_enough_players", "At least two active players are needed.")
    if mode in ("anonymous", "table"):
        require(all(game.can_view_hand(owner, owner)
                    and not any(game.can_view_hand(viewer, owner) for viewer in players if viewer != owner)
                    for owner in players), "non_private_hand", "Submissions require owner-only hands.")
        require(all(len(game.players[owner].hand) >= size for owner in players),
                "insufficient_cards", "Each participant needs enough cards to open the round.")
    if mode == "table":
        require(game.enable_table, "table_disabled", "Enable the table for joint card selection.")
        plan_table_reveal(game, [(owner, [None] * size) for owner in players])
    if mode == "phase":
        require(game.enable_personal_piles, "personal_piles_disabled", "Enable private personal piles for phase sets.")
        require(all(any(len(cards) >= size and private_phase_pile(game, owner, pile)
                        for pile, cards in enumerate(game.personal_piles[owner])) for owner in players),
                "missing_phase_set", "Each participant needs a private phase pile with enough cards.")
    game.group_round = {"mode": mode, "players": players, "size": size,
                        "entries": [], "revealed": False, "winner": None,
                        "ballot_kind": ballot_kind, "disclosure": disclosure}
    label = {"anonymous": "anonymous submissions", "table": "joint card selection", "phase": "joint phase selection",
             "ballot": f"a {ballot_kind} ballot ({disclosure})"}[mode]
    game.log_action("", "group_open", mode=label, count=len(players))


def require_round(game, revealed=False):
    state = game.group_round
    require(state is not None and state["revealed"] == revealed, "group_round_stage",
            "Reveal the group choices first." if revealed else "An unrevealed group round is required.")
    return state


def submitting_player(game, state):
    author = game.current_player_index
    require(author in state["players"] and all(entry["author"] != author for entry in state["entries"]),
            "already_submitted", "Only eligible players who have not submitted may submit.")
    return author


def record_submission(game, state, entry):
    state["entries"].append(entry)
    game.log_action("", "group_submit", count=len(state["entries"]))


def submit_cards(game, indices):
    state = require_round(game)
    require(state["mode"] in ("anonymous", "table"), "wrong_group_mode", "Open a card selection round first.")
    author = submitting_player(game, state)
    player = game.players[author]
    require(isinstance(indices, (list, tuple)) and len(indices) == state["size"]
            and all(type(index) is int and 0 <= index < len(player.hand) for index in indices)
            and len(set(indices)) == len(indices),
            "invalid_submission", f"Choose {state['size']} distinct cards from your hand.")
    require(not player.revealed_indices.intersection(indices), "public_card",
            "Only unrevealed cards can be selected.")
    if state["mode"] == "table":
        require_turn_plays(game, len(indices))
        game.cards_played_this_turn += len(indices)
    cards = [player.hand[index] for index in indices]
    for index in sorted(indices, reverse=True):
        player.play_card(index + 1)
    invalidate_hand_snapshot(game, author)
    record_submission(game, state, {"author": author, "cards": cards})


def submit_vote(game, choice):
    state = require_round(game)
    require(state["mode"] == "ballot", "wrong_group_mode", "Open a secret ballot first.")
    author = submitting_player(game, state)
    kind = state["ballot_kind"]
    require(isinstance(choice, str), "invalid_vote", "Enter a valid ballot choice.")
    if kind == "yes-no":
        choice = choice.lower()
        require(choice in {"yes", "no"}, "invalid_vote", "Choose yes or no.")
    else:
        try:
            number = int(choice)
        except ValueError:
            raise ActionValidationError("invalid_vote", "Enter a whole number.") from None
        if kind == "player":
            number -= 1
            require(number in state["players"], "invalid_target", "Choose an eligible player number.")
        choice = number
    record_submission(game, state, {"author": author, "choice": choice})


def reveal_ballot(game, state):
    kind = state["ballot_kind"]

    def label(choice):
        return f"{choice + 1}. {game.players[choice].name}" if kind == "player" else str(choice)

    if state["disclosure"] == "summary":
        counts = Counter(entry["choice"] for entry in state["entries"])
        results = [(label(choice), count) for choice, count in sorted(counts.items())]
    else:
        results = [(game.players[entry["author"]].name, label(entry["choice"]))
                   for entry in sorted(state["entries"], key=lambda entry: entry["author"])]
    game.log_action("", "group_ballot", results=results, disclosure=state["disclosure"])


def private_phase_pile(game, owner, pile):
    other_players = [viewer for viewer in game.active_player_indices() if viewer != owner]
    return all(game.personal_card_visible(owner, pile, index, owner)
               and not any(game.personal_card_visible(owner, pile, index, viewer) for viewer in other_players)
               for index in range(len(game.personal_piles[owner][pile])))


def phase_cards(game, pile):
    owner = game.current_player_index
    require(game.enable_personal_piles and type(pile) is int and 0 <= pile < len(game.personal_piles[owner]),
            "invalid_phase_pile", "Choose one of your private personal piles.")
    require(private_phase_pile(game, owner, pile), "non_private_pile", "Choose a pile visible only to you.")
    return tuple(game.personal_piles[owner][pile])


def select_phases(game, pile, indices):
    state = require_round(game)
    require(state["mode"] == "phase", "wrong_group_mode", "Open a phase selection round first.")
    author = submitting_player(game, state)
    cards = phase_cards(game, pile)
    require(isinstance(indices, (list, tuple)) and len(indices) == state["size"]
            and all(type(index) is int and 0 <= index < len(cards) for index in indices)
            and len(set(indices)) == len(indices),
            "invalid_phase_choice", f"Choose {state['size']} distinct cards from the private phase set.")
    record_submission(game, state, {"author": author, "cards": [cards[index] for index in indices]})


def named_card_choices(game, entries):
    return [(game.players[entry["author"]].name, entry["cards"].copy())
            for entry in sorted(entries, key=lambda entry: entry["author"])]


def plan_table_reveal(game, submissions):
    planner = copy.copy(game)
    planner.table_cards = list(game.table_cards)
    planned = []
    for owner, cards in submissions:
        planner.current_player_index = owner
        for card in cards:
            position = planner.default_table_position()
            require(position is not None and position in planner.available_table_positions(),
                    "table_full", "Free enough table slots to reveal all selected cards.")
            entry = {"player": game.players[owner].name, "card": card,
                     "position": list(position), "face_up": True}
            planned.append(entry)
            planner.table_cards.append(entry)
    return planned


def reveal_table_choices(game, state):
    entries = sorted(state["entries"], key=lambda entry: entry["author"])
    planned = plan_table_reveal(game, [(entry["author"], entry["cards"]) for entry in entries])
    game.table_cards.extend(planned)
    game.log_action("", "group_table_reveal",
                    choices=named_card_choices(game, entries))
    for entry in entries:
        del entry["cards"]


def reveal_round(game):
    state = require_round(game)
    authors = {entry["author"] for entry in state["entries"]}
    remaining = set(state["players"]).intersection(game.active_player_indices()) - authors
    require(not remaining and bool(authors), "missing_submissions", "Every eligible player must submit before reveal.")
    if state["mode"] == "ballot":
        reveal_ballot(game, state)
    elif state["mode"] == "table":
        reveal_table_choices(game, state)
    elif state["mode"] == "phase":
        game.log_action("", "group_phase_reveal", choices=named_card_choices(game, state["entries"]))
    else:
        SystemRandom().shuffle(state["entries"])
        game.log_action("", "group_reveal", choices=[entry["cards"].copy() for entry in state["entries"]])
    state["revealed"] = True


def choose_winner(game, response):
    state = require_round(game, revealed=True)
    require(state["mode"] == "anonymous", "wrong_group_mode", "Only anonymous responses have a winner.")
    require(state.get("winner") is None, "winner_already_chosen", "The winning response is already recorded.")
    require(type(response) is int and 0 <= response < len(state["entries"]),
            "invalid_response", "Choose a revealed response number.")
    state["winner"] = response
    author = game.players[state["entries"][response]["author"]].name
    game.log_action("", "group_winner", response=response + 1, author=author)


def close_round(game, draw_pile_id="main"):
    state = require_round(game, revealed=True)
    if state["mode"] == "anonymous":
        require(any(info.id == draw_pile_id and info.owner is None for info in game.draw_piles.view()),
                "invalid_draw_pile", "Choose a shared draw pile for the used cards.")
        pile = resolve_draw_pile(game, draw_pile_id)
        pile.cards.extend(card for entry in state["entries"] for card in entry["cards"])
        SystemRandom().shuffle(pile.cards)
    game.group_round = None
    game.log_action("", "group_close")


def pass_hands(game, direction):
    require(direction in ("left", "right"), "invalid_direction", "Choose left or right.")
    require(game.group_round is None, "group_round_pending", "Close the group round before passing hands.")
    require(game.pending_card_exchange is None, "exchange_pending", "Finish the pending exchange first.")
    players = game.active_player_indices()
    require(len(players) >= 2, "not_enough_players", "At least two active players are needed.")
    offset = 1 if direction == "left" else -1
    hands = [(game.players[owner].hand, game.players[owner].revealed_indices) for owner in players]
    for index, (hand, revealed_indices) in enumerate(hands):
        recipient = players[(index + offset) % len(players)]
        player = game.players[recipient]
        player.hand, player.revealed_indices = hand, revealed_indices
        invalidate_hand_snapshot(game, recipient)
    game.log_action("", "group_pass_hands", direction=direction)


def restore_round(state, player_count):
    if state is None:
        return None
    def player(index):
        return type(index) is int and 0 <= index < player_count
    state = copy.deepcopy(state)
    if isinstance(state, dict) and state.get("mode") == "anonymous submissions":
        state["mode"] = "anonymous"
    if (not isinstance(state, dict) or state.get("mode") not in ("anonymous", "ballot", "table", "phase")
            or type(state.get("size")) is not int or state["size"] < 1
            or type(state.get("revealed")) is not bool
            or not isinstance(state.get("players"), list) or not all(map(player, state["players"]))
            or len(set(state["players"])) != len(state["players"])
            or not isinstance(state.get("entries"), list)
            or any(not isinstance(entry, dict) or not player(entry.get("author"))
                   or entry["author"] not in state["players"] for entry in state["entries"])
            or len({entry["author"] for entry in state["entries"]}) != len(state["entries"])):
        raise ValueError("Invalid saved group round.")
    if state["mode"] == "ballot":
        kind = state.get("ballot_kind")
        if (kind not in ("yes-no", "number", "player") or state.get("disclosure") not in ("summary", "named")
                or any(not valid_vote(entry.get("choice"), kind, state["players"]) for entry in state["entries"])):
            raise ValueError("Invalid saved ballot.")
    elif not (state["mode"] == "table" and state["revealed"]) and any(not isinstance(entry.get("cards"), list) or len(entry["cards"]) != state["size"]
             or not all(isinstance(card, str) for card in entry["cards"]) for entry in state["entries"]):
        raise ValueError("Invalid saved response.")
    winner = state.get("winner")
    if winner is not None and (state["mode"] != "anonymous" or not state["revealed"] or type(winner) is not int
                               or not 0 <= winner < len(state["entries"])):
        raise ValueError("Invalid saved winning response.")
    return state


def valid_vote(choice, kind, players):
    if kind == "yes-no":
        return choice in ("yes", "no")
    return type(choice) is int and (kind == "number" or choice in players)


GROUP_ACTIONS = {
    "group_open": open_round,
    "group_submit": submit_cards,
    "group_vote": submit_vote,
    "group_select_phases": select_phases,
    "group_phase_cards": phase_cards,
    "group_pass_hands": pass_hands,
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
        if action == "group_phase_cards":
            cards = phase_cards(game, **parameters)
            return ActionResult(True, value=cards, message="Private phase set ready.")
        session.run(GROUP_ACTIONS[action], game, record_undo=False, **parameters)
    except ActionValidationError as error:
        return ActionResult(False, message=str(error), code=error.code)
    messages = tuple(game.game_log[log_start:])
    return ActionResult(True, changed=True, message=messages[0], messages=messages,
                        checkpoint_error=session.last_checkpoint_error)
