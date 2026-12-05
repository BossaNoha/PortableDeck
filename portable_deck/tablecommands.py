"""Shared command vocabulary for the table and reaction controls."""
from .core import tableobjects
from .core.actionerrors import ActionValidationError
from .core.session import ActionResult


# Each entry supplies the usage, model operation and positional argument types.
HANDOFF_COMMANDS = {"react-as", "return-reaction"}

COMMANDS = {
    "queue-effect": ("DESCRIPTION [CARD]", tableobjects.queue_effect, (str, int)),
    "effects": ("", tableobjects.list_effects, ()),
    "finish-effect": ("EFFECT resolve|cancel", tableobjects.finish_effect, (int, str)),
    "react-as": ("PLAYER", tableobjects.begin_reaction, (int,)),
    "return-reaction": ("", tableobjects.end_reaction, ()),
    "card-control": ("CARD PLAYER", tableobjects.change_control, (int, int)),
    "return-control": ("CARD", tableobjects.return_control, (int,)),
    "create-token": ("NAME", tableobjects.create_token, (str,)),
    "copy-card": ("CARD", tableobjects.copy_card, (int,)),
    "remove-object": ("CARD", tableobjects.remove_object, (int,)),
    "attach-card": ("CHILD HOST", tableobjects.attach_card, (int, int)),
    "attach-token": ("HOST NAME", tableobjects.attach_marker, (int, str)),
    "detach": ("HOST ATTACHMENT", tableobjects.detach, (int, int)),
    "card-counter": ("CARD NAME VALUE", tableobjects.set_counter, (int, str, int)),
    "card-status": ("CARD ready|exhausted", tableobjects.set_status, (int, str)),
    "card-marker": ("CARD NAME add|remove", tableobjects.set_marker, (int, str, str)),
    "inspect-card": ("CARD", tableobjects.inspect_card, (int,)),
    "add-face": ("CARD NAME [IMAGE]", tableobjects.add_face, (int, str, str)),
    "set-face": ("CARD NAME", tableobjects.set_face, (int, str)),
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
            message = operation(game, *values)
            game.log_action(actor, "table_operation", message=message)
            return message

        message = session.run(apply)
    except ActionValidationError as error:
        return ActionResult(False, message=str(error), code=error.code)
    except ValueError as error:
        return ActionResult(False, message=str(error), code="invalid_parameters")
    return ActionResult(True, changed=True, message=message,
                        messages=(message,), checkpoint_error=session.last_checkpoint_error)


READ_ONLY = {"inspect-card", "effects"}

