"""Random setup roles and role-specific knowledge for the active hotseat viewer."""
import random
from collections import Counter
from .actionerrors import ActionValidationError


def normalize_secret_role_setup(setup, player_count):
    if setup is None or setup == {}:
        return {}
    if not isinstance(setup, dict) or set(setup) - {"roles", "rules"}:
        raise ValueError("Secret role setup accepts roles and rules.")
    roles = setup.get("roles")
    if (not isinstance(roles, dict) or not roles
            or any(not isinstance(role, str) or not role.strip() or type(count) is not int or count < 1
                   for role, count in roles.items()) or sum(roles.values()) != player_count):
        raise ValueError("Secret role counts must add up to the number of seats.")
    rules = setup.get("rules", [])
    if not isinstance(rules, list):
        raise ValueError("Secret role knowledge rules must be a list.")
    normalized = []
    for rule in rules:
        if not isinstance(rule, dict) or set(rule) - {"viewer", "target", "indicator", "min", "max"}:
            raise ValueError("Invalid secret role knowledge rule.")
        viewer, target = rule.get("viewer"), rule.get("target")
        indicator = rule.get("indicator")
        minimum, maximum = rule.get("min", 0), rule.get("max", player_count)
        if (not isinstance(viewer, str) or viewer not in roles or not isinstance(target, str) or target not in roles
                or not isinstance(indicator, str) or not indicator.strip() or type(minimum) is not int
                or type(maximum) is not int or not 0 <= minimum <= maximum <= player_count):
            raise ValueError("Knowledge rules need valid viewer and target roles, an indicator and valid count bounds.")
        normalized.append({"viewer": viewer, "target": target, "indicator": indicator, "min": minimum, "max": maximum})
    return {"roles": dict(roles), "rules": normalized}


def deal_secret_roles(game):
    roles = [role for role, count in game.secret_role_setup.get("roles", {}).items() for _ in range(count)]
    random.shuffle(roles)
    game.secret_role_assignments = roles


def validate_secret_role_assignments(setup, assignments):
    if (not isinstance(assignments, list) or any(not isinstance(role, str) for role in assignments)
            or assignments and Counter(assignments) != setup.get("roles", {})):
        raise ValueError("Invalid saved secret role assignments.")


def read_secret_role(game, viewer):
    if type(viewer) is not int or viewer != game.current_player_index:
        raise ActionValidationError("access_denied", "Only the active viewer can see their initial knowledge.")
    roles = game.secret_role_assignments
    if not roles:
        raise ActionValidationError("roles_unavailable", "No secret roles have been dealt.")
    own_role = roles[viewer]
    knowledge = []
    for rule in game.secret_role_setup["rules"]:
        if own_role != rule["viewer"]:
            continue
        targets = [i for i, role in enumerate(roles) if i != viewer and role == rule["target"]]
        if rule["min"] <= len(targets) <= rule["max"]:
            knowledge.extend({"player": game.players[i].name, "indicator": rule["indicator"]} for i in targets)
    return {"role": own_role, "knowledge": knowledge}
