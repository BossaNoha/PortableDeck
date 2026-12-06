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
