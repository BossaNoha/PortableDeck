"""Physical cards retain identity while using the existing label interface."""
from dataclasses import dataclass
from uuid import uuid4


@dataclass(frozen=True)
class CardDefinition:
    label: str


class CardInstance(str):
    def __new__(cls, definition, instance_id=None):
        instance = super().__new__(cls, definition.label)
        instance.definition = definition
        instance.instance_id = instance_id or uuid4().hex
        return instance

    def __reduce__(self):
        return type(self), (self.definition, self.instance_id)


def instantiate(labels):
    definitions = {}
    return [CardInstance(definitions.setdefault(label, CardDefinition(label))) for label in labels]


def encode_cards(value):
    if isinstance(value, CardInstance):
        return {"$card": value.instance_id, "label": str(value)}
    if isinstance(value, dict):
        return {key: encode_cards(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return type(value)(encode_cards(item) for item in value)
    return value


def decode_cards(value):
    if isinstance(value, dict):
        if set(value) == {"$card", "label"}:
            card_id, label = value["$card"], value["label"]
            if not isinstance(card_id, str) or not card_id or not isinstance(label, str) or not label:
                raise ValueError("Invalid saved card instance.")
            return CardInstance(CardDefinition(label), card_id)
        return {key: decode_cards(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return type(value)(decode_cards(item) for item in value)
    return value
