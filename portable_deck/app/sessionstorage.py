"""JSON session files, atomic writes and legacy external-deck resolution."""
import json
import os
from uuid import uuid4

from ..core.deck import Deck
from ..core.gamesession import export_session, restore_session
from .sessionview import table_view_from_state


def save_session(game, path, *, client_state=None):
    state = export_session(game)
    if client_state is not None:
        state["client_state"] = client_state
    write_json(path, state)


def write_json(path, state, *, overwrite=True):
    path = os.fspath(path)
    directory = os.path.dirname(os.path.abspath(path))
    os.makedirs(directory, exist_ok=True)
    temporary_path = f"{path}.{uuid4().hex}.tmp"
    try:
        with open(temporary_path, "x", encoding="utf-8") as session_file:
            json.dump(state, session_file, indent=2)
        if overwrite:
            os.replace(temporary_path, path)
        elif os.name == "nt":
            os.rename(temporary_path, path)
        else:
            os.link(temporary_path, path)
            os.unlink(temporary_path)
    except Exception:
        if os.path.exists(temporary_path):
            os.remove(temporary_path)
        raise


def load_session(game_class, path):
    """Load game state only, without attaching client presentation state."""
    game, _ = _load_session(game_class, path)
    return game


def load_session_with_view(game_class, path):
    """Load game and separate table view from the same file read."""
    game, state = _load_session(game_class, path)
    return game, table_view_from_state(state)


def load_game_with_origin(game_class, path):
    game, state = _load_session(game_class, path)
    client_state = state.get("client_state")
    origin = client_state.get("session_id") if isinstance(client_state, dict) else None
    return game, table_view_from_state(state), origin


def _load_session(game_class, path):
    with open(path, "r", encoding="utf-8") as session_file:
        state = json.load(session_file)
    if "deck_types" not in state and "deck_cards" not in state:
        deck = Deck(state["deck_path"])
        state["deck_types"] = deck.types
        state["deck_cards"] = deck.cards
    game = restore_session(game_class, state)
    if os.path.basename(path).lower() != "last_session.json" and os.path.basename(os.path.dirname(os.path.abspath(path))).lower() != "autosaves":
        game.named_save_path = os.path.abspath(path)
    return game, state
