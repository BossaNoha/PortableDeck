"""Physical cards retain identity while using the existing label interface."""
from dataclasses import dataclass
from uuid import uuid4


@dataclass(frozen=True)
class CardDefinition:
    label: str
    image: str = ''
    back: str = ''


class CardInstance(str):
    def __new__(cls, definition, instance_id=None):
        instance = super().__new__(cls, definition.label)
        instance.definition = definition
        instance.instance_id = instance_id or uuid4().hex
        return instance

    def __reduce__(self):
        return type(self), (self.definition, self.instance_id)


def instantiate(labels, artwork=()):
    artwork = {label: (image, back) for label, image, back in artwork}
    definitions = {}
    return [CardInstance(definitions.setdefault(label, CardDefinition(label, *artwork.get(label, ('', '')))))
            for label in labels]


def encode_cards(value):
    if isinstance(value, CardInstance):
        return {"$card": value.instance_id, "label": str(value),
                "image": value.definition.image, "back": value.definition.back}
    if isinstance(value, dict):
        return {key: encode_cards(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return type(value)(encode_cards(item) for item in value)
    return value


def decode_cards(value):
    if isinstance(value, dict):
        if "$card" in value:
            card_id, label = value["$card"], value["label"]
            if not isinstance(card_id, str) or not card_id or not isinstance(label, str) or not label:
                raise ValueError("Invalid saved card instance.")
            image, back = value.get("image", ""), value.get("back", "")
            if not isinstance(image, str) or not isinstance(back, str):
                raise ValueError("Invalid saved artwork.")
            return CardInstance(CardDefinition(label, image, back), card_id)
        return {key: decode_cards(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return type(value)(decode_cards(item) for item in value)
    return value


def pack_session_cards(state):
    """Preserve existing label fields and store identity at each card occurrence."""
    instances = []

    def pack(value, path):
        if isinstance(value, CardInstance):
            instances.append([path, encode_cards(value)])
            return str(value)
        if isinstance(value, dict):
            return {key: pack(item, [*path, str(key)]) for key, item in value.items()}
        if isinstance(value, (list, tuple)):
            return type(value)(pack(item, [*path, index]) for index, item in enumerate(value))
        return value

    result = pack(state, [])
    result["card_instances"] = instances
    return result


def unpack_session_cards(state):
    state = decode_cards(state)
    instances = {tuple(path): decode_cards(data) for path, data in state.pop("card_instances", [])}

    def unpack(value, path):
        if path in instances:
            card = instances.pop(path)
            if not isinstance(card, CardInstance) or value != card:
                raise ValueError("Saved card identity does not match its label.")
            return card
        if isinstance(value, dict):
            return {key: unpack(item, (*path, str(key))) for key, item in value.items()}
        if isinstance(value, (list, tuple)):
            return type(value)(unpack(item, (*path, index)) for index, item in enumerate(value))
        return value

    result = unpack(state, ())
    if instances:
        raise ValueError("Saved card identity points outside the session.")
    return result


def assign_legacy_cards(game):
    """Create distinct identities where an older format recorded only labels."""
    def instance(card):
        return card if isinstance(card, CardInstance) else CardInstance(CardDefinition(card))

    zones = [player.hand for player in game.players]
    zones.extend(game.draw_piles.get(pile.id).cards for pile in game.draw_piles.view())
    zones.extend(pile for _, pile in game.all_discard_piles())
    zones.extend(pile for group in game.personal_piles for pile in group)
    zones.append(game.secret_archive)
    for zone in zones:
        zone[:] = [instance(card) for card in zone]
    for entry in game.table_cards:
        entry["card"] = instance(entry["card"])
