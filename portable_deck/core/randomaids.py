"""Independent rolls using numbered or symbolic dice."""
from random import choice


def labels(value):
    entries = [label.strip() for label in value.split("|")]
    if any(not label for label in entries):
        raise ValueError("Provide non-empty labels separated by |.")
    return entries


def roll(_game, die, count=1):
    if not 1 <= count <= 100:
        raise ValueError("Roll between 1 and 100 dice.")
    if die.isdecimal():
        sides = int(die)
        if not 2 <= sides <= 10000:
            raise ValueError("A numbered die needs 2 to 10000 sides.")
        faces = range(1, sides + 1)
    else:
        faces = labels(die)
        if len(faces) < 2:
            raise ValueError("A symbolic die needs at least two faces.")
    return "Rolled: " + ", ".join(str(choice(faces)) for _ in range(count))

def configure_bag(game, name, tokens):
    name = name.strip()
    if not name:
        raise ValueError("Provide a bag name.")
    entries = labels(tokens)
    game.token_bags[name] = entries
    return f"Filled {name} with {len(entries)} token(s)."


def draw_bag(game, name, mode, visibility="public"):
    if mode not in {"return", "keep"} or visibility not in {"public", "private"}:
        raise ValueError("Choose return or keep, followed by public or private.")
    entries = game.token_bags.get(name)
    if entries is None:
        raise ValueError(f"No bag named {name}.")
    if not entries:
        raise ValueError(f"Bag {name} is empty.")
    index = choice(range(len(entries)))
    token = entries[index]
    if mode == "keep":
        entries.pop(index)
    if visibility == "private":
        return f"Drew privately from {name}.", token
    return f"Drew from {name}: {token}."


def list_bags(game):
    return "\n".join(f"{name}: {len(entries)} token(s)" for name, entries in game.token_bags.items()) or "No token bags."
