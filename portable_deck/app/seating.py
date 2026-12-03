"""Persistence for a seating and the games played within it."""
import json
from dataclasses import dataclass, replace
from pathlib import Path
from uuid import UUID, uuid4

from .sessionstorage import write_json
from ..core.settingsvalidation import validate_structure


@dataclass(frozen=True)
class Seating:
    id: str
    name: str
    players: tuple[str, ...]
    settings: dict
    rules: str = ""

    @classmethod
    def create(cls, name, players, settings):
        return cls(uuid4().hex, "", (), settings).with_roster(name, players)

    def with_roster(self, name, players):
        name = name.strip()
        players = tuple(player.strip() for player in players)
        if not name:
            raise ValueError("Enter a session name.")
        if not 1 <= len(players) <= 20 or not all(players):
            raise ValueError("Enter names for 1 to 20 players.")
        if len({player.casefold() for player in players}) != len(players):
            raise ValueError("Player names must be unique, ignoring case.")
        return replace(self, name=name, players=players)

    def game_settings(self, settings=None):
        return {
            **(self.settings if settings is None else settings),
            "num_players": len(self.players),
            "use_custom_player_names": True,
            "player_names": list(self.players),
        }

    def new_game_settings(self):
        settings = self.game_settings()
        # Hidden options can still refer to the roster used before teams or
        # Dealer were switched off. Keep them in the session for later editing.
        roles_enabled = settings["enable_roles_teams"]
        if not (roles_enabled and settings["enable_teams"]):
            settings.update(enable_teams=False, team_count=1, team_names=[], player_teams=[])
        if not (roles_enabled and settings["enable_dealer"]):
            settings.update(enable_dealer=False, dealer_players=[])
        return settings


class SeatingStore:
    def __init__(self, saves_dir):
        self.root = Path(saves_dir) / "sessions"
        self.last = self.root / "last.json"

    def folder(self, seating):
        return self.root / seating.id

    def save(self, seating):
        write_json(self.folder(seating) / "session.json", {
            "format": "portable-deck-session", "version": 1,
            "id": seating.id, "name": seating.name, "players": seating.players,
            "settings": seating.game_settings(), "rules": seating.rules,
        })

    def load(self, path):
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        if (not isinstance(data, dict) or data.get("format") != "portable-deck-session"
                or type(data.get("version")) is not int or data["version"] != 1):
            raise ValueError("Choose a session saved in the current session format.")
        identifier = data.get("id")
        if not isinstance(identifier, str) or UUID(identifier).hex != identifier:
            raise ValueError("Invalid session ID.")
        name, players, rules = data.get("name"), data.get("players"), data.get("rules", "")
        if (not isinstance(name, str) or not isinstance(players, list)
                or not all(isinstance(player, str) for player in players) or not isinstance(rules, str)):
            raise ValueError("Invalid session details.")
        settings = validate_structure(data.get("settings"))
        return Seating(identifier, name, (), settings, rules).with_roster(name, players)

    def remember(self, seating):
        write_json(self.last, seating.id)

    def resume(self):
        identifier = json.loads(self.last.read_text(encoding="utf-8"))
        if not isinstance(identifier, str) or UUID(identifier).hex != identifier:
            raise ValueError("Invalid last session ID.")
        return self.load(self.root / identifier / "session.json")

    def entries(self):
        entries = []
        for path in self.root.glob("*/session.json"):
            try:
                seating = self.load(path)
            except (OSError, ValueError, TypeError):
                continue
            entries.append((seating, path))
        return sorted(entries, key=lambda item: (item[0].name.casefold(), item[0].id))


def matching_names(game, seating):
    """Match names in saved seat order, or require an explicit mapping."""
    if len(game.players) != len(seating.players):
        raise ValueError(f"This game has {len(game.players)} players. "
                         f"The session has {len(seating.players)} players.")
    by_name = {name.casefold(): name for name in seating.players}
    names = [player.name.casefold() for player in game.players]
    if set(names) == set(by_name):
        return [by_name[name] for name in names]
    return None


def assign_game_names(game, seating, names):
    """Keep the saved seat order and all index-based game state intact."""
    if len(names) != len(game.players) or sorted(names) != sorted(seating.players):
        raise ValueError("Assign each session player to exactly one saved seat.")
    for player, name in zip(game.players, names):
        player.name = name
    for snapshot in game.undo_stack:
        for player, name in zip(snapshot["players"], names):
            player["name"] = name
