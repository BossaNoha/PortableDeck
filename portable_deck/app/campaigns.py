"""Campaign progress and scenario decks in a separate, versioned JSON file."""
import json
from contextlib import contextmanager
from pathlib import Path

from ..core.deckdefinition import DeckDefinition
from ..core.session import ActionResult
from .sessionstorage import write_json


FORMAT = "portable-deck-campaign-v1"
COMMANDS = {
    "campaign-create": "FILE NAME",
    "campaign-show": "FILE",
    "campaign-xp": "FILE PLAYER DELTA",
    "campaign-story": "FILE KEY JSON_VALUE",
    "campaign-deck": "FILE SCENARIO [DECK_FILE]",
    "campaign-export": "FILE SCENARIO OUTPUT_DECK",
}
ARITIES = {
    "campaign-create": (2,),
    "campaign-show": (1,),
    "campaign-xp": (3,),
    "campaign-story": (3,),
    "campaign-deck": (2, 3),
    "campaign-export": (3,),
}


def read_json(path):
    with open(path, encoding="utf-8") as source:
        return json.load(source)


def load_campaign(path):
    data = read_json(path)
    if (not isinstance(data, dict) or data.get("format") != FORMAT
            or not isinstance(data.get("name"), str)
            or any(not isinstance(data.get(field), dict) for field in ("xp", "story", "decks"))
            or not isinstance(data.get("log"), list)
            or any(type(value) is not int or value < 0 for value in data["xp"].values())):
        raise ValueError("Invalid or unsupported campaign file.")
    return data


@contextmanager
def lock_campaign(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    lock = path.with_name(path.name + ".lock")
    try:
        handle = lock.open("x")
    except FileExistsError as error:
        raise ValueError("Campaign is locked by another edit.") from error
    try:
        with handle:
            yield
    finally:
        lock.unlink()


def required_name(value):
    name = value.strip()
    if not name:
        raise ValueError("Names and keys must contain text.")
    return name


def update_campaign(game, command, path, args):
    with lock_campaign(path):
        name = required_name(args[0])
        if command == "campaign-create":
            data = {"format": FORMAT, "name": name, "xp": {}, "story": {}, "decks": {}, "log": []}
            message = f"Created campaign {name}."
        else:
            data = load_campaign(path)
            if command == "campaign-xp":
                xp = data["xp"].get(name, 0) + int(args[1])
                if xp < 0:
                    raise ValueError("Campaign experience cannot be negative.")
                data["xp"][name] = xp
                message = f"{name} now has {xp} XP."
            elif command == "campaign-story":
                value = json.loads(args[1])
                # Validate nested values as standard JSON before touching disk.
                json.dumps(value, allow_nan=False)
                data["story"][name] = value
                message = f"Set story variable {name}."
            else:
                definition = (DeckDefinition.from_data(read_json(args[1]))
                              if len(args) == 2 else game.deck.definition)
                data["decks"][name] = definition.to_data()
                message = f"Stored deck for scenario {name}."
        data["log"].append(message)
        write_json(path, data, overwrite=command != "campaign-create")
    return message


def execute_campaign(game, command, arguments):
    if len(arguments) not in ARITIES[command]:
        return ActionResult(False, message=f"Use {command} {COMMANDS[command]}.", code="invalid_parameters")
    try:
        path = Path(arguments[0]).resolve()
        args = arguments[1:]
        if command == "campaign-show":
            data = load_campaign(path)
            summary = {**data, "decks": sorted(data["decks"])}
            del summary["format"]
            message = json.dumps(summary, indent=2, ensure_ascii=False)
        elif command == "campaign-export":
            data = load_campaign(path)
            name, destination = args
            if name not in data["decks"]:
                raise ValueError(f"No campaign deck for scenario {name}.")
            definition = DeckDefinition.from_data(data["decks"][name])
            write_json(destination, definition.to_data(), overwrite=False)
            message = f"Exported scenario {name}."
        else:
            message = update_campaign(game, command, path, args)
    except (OSError, ValueError, RuntimeError) as error:
        return ActionResult(False, message=str(error), code="campaign_error")
    return ActionResult(True, changed=command != "campaign-show", message=message)
