"""Shared command vocabulary for the table and reaction controls."""
from .core import namedresources, randomaids, spatialrelations, tablegeometry, tableobjects
from .core.actionerrors import ActionValidationError
from .core.session import ActionResult


# Each entry supplies the usage, model operation and positional argument types.
HANDOFF_COMMANDS = {"react-as", "return-reaction"}

COMMANDS = {
    "resource-define": ("NAME STOCK PLAYER_LIMIT [STOCK_LIMIT]", namedresources.define_resource, (str, int, int, int)),
    "resource-change": ("NAME ACCOUNT DELTA", namedresources.change_resource, (str, str, int)),
    "resource-transfer": ("NAME SOURCE TARGET AMOUNT", namedresources.transfer_resource, (str, str, str, int)),
    "resources": ("", namedresources.list_resources, ()),
    "bag-fill": ("NAME TOKENS", randomaids.configure_bag, (str, str)),
    "bag-draw": ("NAME return|keep [public|private]", randomaids.draw_bag, (str, str, str)),
    "bags": ("", randomaids.list_bags, ()),
    "roll": ("SIDES_OR_FACES [COUNT]", randomaids.roll, (str, int)),
    "relate": ("SOURCE TARGET KIND [VALUE]", spatialrelations.relate, (int, int, str, str)),
    "remove-relation": ("SOURCE TARGET KIND", spatialrelations.remove_relation, (int, int, str)),
    "spatial-relations": ("[CARD]", spatialrelations.describe_relations, (int,)),
    "visible-parts": ("CARD", tablegeometry.visible_parts, (int,)),
    "unsplay-pile": ("CARD", tablegeometry.unsplay_pile, (int,)),
    "splay-pile": ("DIRECTION CARDS", tablegeometry.splay_pile, (str, str)),
    "active-part": ("CARD AREA", tablegeometry.set_active_area, (int, str)),
    "remove-part": ("CARD NAME", tablegeometry.remove_part, (int, str)),
    "card-part": ("CARD NAME X Y WIDTH HEIGHT", tablegeometry.set_part, (int, str, int, int, int, int)),
    "place-card": ("CARD X Y LAYER", tablegeometry.place_card, (int, int, int, int)),
    "rotate-card": ("CARD DEGREES", tablegeometry.rotate_card, (int, int)),
    "react-as": ("PLAYER", tableobjects.begin_reaction, (int,)),
    "return-reaction": ("", tableobjects.end_reaction, ()),
    "card-control": ("CARD PLAYER", tableobjects.change_control, (int, int)),
    "return-control": ("CARD", tableobjects.return_control, (int,)),
    "create-token": ("NAME", tableobjects.create_token, (str,)),
    "copy-card": ("CARD", tableobjects.copy_card, (int,)),
    "remove-object": ("CARD", tableobjects.remove_object, (int,)),
    "inspect-card": ("CARD", tableobjects.inspect_card, (int,)),
}


def execute_table_command(session, command, arguments):
    usage, operation, types = COMMANDS[command]
    required = sum(not part.startswith("[") for part in usage.split())
    if not required <= len(arguments) <= len(types):
        return ActionResult(False, message=f"Use {command} {usage}.", code="invalid_parameters")
    game = session.game
    if (game.pending_shared_offer is not None or game.group_round is not None
            or game.current_player_index not in game.active_player_indices()):
        return ActionResult(False, message="Finish the current activity first.", code="action_unavailable")
    try:
        values = [convert(value) for convert, value in zip(types, arguments)]
        if command in READ_ONLY:
            return ActionResult(True, message=operation(game, *values))
        actor = game.players[game.current_player_index].name

        def apply():
            outcome = operation(game, *values)
            message, private = outcome if isinstance(outcome, tuple) else (outcome, None)
            game.log_action(actor, "table_operation", message=message)
            return message, private

        message, private = session.run(apply)
    except ActionValidationError as error:
        return ActionResult(False, message=str(error), code=error.code)
    except ValueError as error:
        return ActionResult(False, message=str(error), code="invalid_parameters")
    return ActionResult(True, changed=True, value=private, message=message,
                        messages=(message,), checkpoint_error=session.last_checkpoint_error)


READ_ONLY = {"bags", "resources", "inspect-card", "visible-parts", "spatial-relations"}

