"""Shared settings validation. No widgets or presentation dependencies."""
import copy
import inspect
from pathlib import Path
from .settingsschema import DEFAULT_SETTINGS
from .game import Game
from .gamecreation import create_configured_game
from .deckcapacity import DealInputError, deck_capacity, validate_deal_counts


def resolve_deck_path(path):
    return str(Path(__file__).resolve().parents[2] / path)



class SettingsValidationError(ValueError):
    """A validation failure with the affected fields for tolerant importers."""
    def __init__(self, message, *fields):
        super().__init__(message)
        self.fields = fields


def invalid(message, *fields):
    raise SettingsValidationError(message, *fields)

def validate_structure(values):
    if not isinstance(values, dict):
        raise ValueError("The settings file must contain a settings object.")
    settings = copy.deepcopy(DEFAULT_SETTINGS)
    settings.update({key: copy.deepcopy(value) for key, value in values.items() if key in DEFAULT_SETTINGS})
    for key, default in DEFAULT_SETTINGS.items():
        if type(settings[key]) is not type(default):
            invalid(f"Invalid value for {key}: expected {type(default).__name__}.", key)
    for key in ("player_names", "team_names"):
        if any(not isinstance(value, str) for value in settings[key]):
            invalid(f"{key} must contain names as text.", key)
    if any(type(value) is not bool for value in settings["dealer_players"]):
        invalid("Dealer flags must be true or false.", "dealer_players")
    if any(value is not None and not isinstance(value, str) for value in settings["player_teams"]):
        invalid("Team assignments must contain team identifiers or null.", "player_teams")
    if any(type(value) is not int or not 0 <= value <= 20 for value in settings["personal_pile_counts"]):
        invalid("Personal pile counts must be integers between 0 and 20.", "personal_pile_counts")
    for rule in settings["cards_visibility"]:
        if (not isinstance(rule, dict) or not isinstance(rule.get("players"), list)
                or not isinstance(rule.get("teams"), list)
                or any(type(i) is not int or i < 0 for i in rule["players"])
                or any(not isinstance(team, str) for team in rule["teams"])):
            invalid("Invalid hand visibility permissions.", "cards_visibility")
    for key in ("interaction_options",):
        if any(type(value) is not bool for value in settings[key].values()):
            invalid(f"{key} options must be true or false.", key)
    conditions = settings["leave_conditions"]
    for key in ("own_score", "opponent_score", "no_chips"):
        if key in conditions and type(conditions[key]) is not bool:
            invalid(f"Leaving condition {key} must be true or false.", "leave_conditions")
    if any(not isinstance(group, list) or any(not isinstance(rule, dict) for rule in group)
           for group in settings["personal_pile_settings"]):
        invalid("Invalid personal pile settings.", "personal_pile_settings")
    for group in settings["personal_pile_settings"]:
        for rule in group:
            if "ordered" in rule and type(rule["ordered"]) is not bool:
                invalid("Personal pile ordered must be true or false.", "personal_pile_settings")
    return settings


def validate_settings_and_game(values):
    """Validate settings and return their independent copy and prepared Game.

    The game is constructed but has not shuffled/dealt or started its log yet.
    """
    if not isinstance(values, dict):
        raise ValueError("The settings file must contain a settings object.")
    settings = validate_structure(values)
    try:
        validate_deal_counts(settings["num_players"], settings["cards_per_player"])
    except DealInputError as error:
        invalid(str(error), error.field)
    if not 1 <= settings["autosave_count"] <= 1000:
        invalid("Autosaves to keep must be between 1 and 1000.", "autosave_count")
    for key, low, high in (("max_table_rows", 1, 20), ("max_table_columns", 1, 20),
                           ("shared_discard_pile_count", 1, 20), ("personal_pile_count", 1, 20)):
        if not low <= settings[key] <= high:
            invalid(f"{key} must be between {low} and {high}.", key)
    if not 0 <= settings["personal_discard_pile_count"] <= 20:
        invalid("Personal discard count must be between 0 and 20.", "personal_discard_pile_count")
    if settings["minimum_bet"] < 1:
        invalid("Minimum bet must be positive and starting balance non-negative.", "minimum_bet")
    if settings["starting_balance"] < 0:
        invalid("Minimum bet must be positive and starting balance non-negative.", "starting_balance")
    if settings["target_score"] < 1:
        invalid("Target score must be positive.", "target_score")
    if settings["score_warning"] < 0 or (settings["enable_target_score"] and settings["enable_score_warning"]
                                         and settings["score_warning"] >= settings["target_score"]):
        invalid("Warning score must be non-negative and below the target.", "score_warning")
    count = settings["num_players"]
    if not 1 <= settings["team_count"] <= count:
        invalid("The total team count, including Dealer, cannot exceed the player count.", "team_count")
    if any(not name.strip() for name in settings["team_names"]):
        invalid("Team names must be non-empty text.", "team_names")
    regular = settings["team_count"] - int(settings["enable_dealer"]) if settings["enable_teams"] else 0
    teams = {f"team_{i + 1}" for i in range(regular)} | {None, "dealer"}
    if settings["player_teams"] and (len(settings["player_teams"]) != count
                                    or any(team not in teams for team in settings["player_teams"])):
        invalid("Assign each player to an existing team or leave them unassigned.", "player_teams")
    if settings["dealer_players"] and len(settings["dealer_players"]) != count:
        invalid("Provide a dealer flag for each player.", "dealer_players")
    if settings["use_custom_player_names"] and (len(settings["player_names"]) != count
                                               or any(not name.strip() for name in settings["player_names"])):
        invalid("Enter a non-empty name for every player.", "player_names")
    if settings["unequal_personal_piles"] and len(settings["personal_pile_counts"]) != count:
        invalid("Provide a personal pile count for each player.", "personal_pile_counts")
    if not 0 <= settings["personal_discard_pile_count"] <= 20:
        invalid("Personal discard pile count must be between 0 and 20.", "personal_discard_pile_count")
    for key, allowed in (("draw_from_discard_mode", {"top", "any"}),
                         ("occupied_slot_action", {"invalid", "swap"})):
        if settings[key] not in allowed:
            invalid(f"Invalid option for {key}.", key)
    conditions = settings["leave_conditions"]
    if any(not isinstance(conditions.get(key, default), str) or conditions.get(key, default) not in allowed
           for key, default, allowed in (("match", "all", {"all", "any"}),
               ("own_score_at", "target", {"target", "warning"}),
               ("opponent_score_at", "target", {"target", "warning"}))):
        invalid("Invalid leaving condition.", "leave_conditions")
    for group in settings["personal_pile_settings"]:
        for rule in group:
            for key, default, allowed in (
                ("access", "owner", {"none", "everyone", "team", "owner", "team_dealer", "dealer_only", "owner_dealer", "everyone_but_owner", "team_but_member"}),
                ("visibility", "public", {"public", "private", "hidden", "top"}),
                ("order_by", "time", {"time", "size"}), ("new_card", "top", {"top", "bottom"}),
                ("size_order", "up", {"up", "down"})):
                if not isinstance(rule.get(key, default), str) or rule.get(key, default) not in allowed:
                    invalid("Invalid personal pile settings.", "personal_pile_settings")
    if any(any(i >= count for i in rule["players"]) for rule in settings["cards_visibility"]):
        invalid("Invalid hand visibility permissions.", "cards_visibility")
    params = inspect.signature(Game).parameters
    from .drawpilesetup import normalize_draw_pile_setup
    try:
        settings["draw_pile_setup"] = normalize_draw_pile_setup(settings["draw_pile_setup"], settings["num_players"])
    except ValueError as error:
        invalid(str(error), "draw_pile_setup")
    from .drawpilesetup import normalize_hand_sources
    try:
        settings["initial_hand_sources"] = normalize_hand_sources(settings["deal_starting_hands_from_piles"], settings["initial_hand_sources"], settings["num_players"])
    except ValueError as error:
        invalid(str(error), "initial_hand_sources")
    from .drawrecycling import normalize_recycling
    try:
        settings["draw_pile_recycling"] = normalize_recycling(settings["draw_pile_recycling"], settings["draw_pile_setup"], settings["shared_discard_pile_count"], settings["personal_discard_pile_count"])
    except ValueError as error:
        invalid(str(error), "draw_pile_recycling")
    from .initialpersonalpiles import normalize_initial_personal_piles
    try:
        counts = (settings["personal_pile_counts"] if settings["unequal_personal_piles"]
                  else [settings["personal_pile_count"]] * count)
        settings["initial_personal_piles"] = normalize_initial_personal_piles(
            settings["enable_initial_personal_piles"], settings["initial_personal_piles"], counts)
    except ValueError as error:
        invalid(str(error), "initial_personal_piles")
    from .initialtable import validate_initial_table, normalize_initial_table_layout, normalize_initial_table_sources
    try:
        validate_initial_table(settings["enable_initial_table_cards"], settings["initial_table_card_count"], settings["initial_table_source"])
        settings["initial_table_sources"] = normalize_initial_table_sources(settings["enable_initial_table_sources"],
            settings["initial_table_sources"], settings["initial_table_card_count"])
        settings["initial_table_layout"] = normalize_initial_table_layout(settings["enable_initial_table_layout"],
            settings["initial_table_layout"], settings["initial_table_card_count"])
    except ValueError as error:
        invalid(str(error), "enable_initial_table_cards", "initial_table_card_count", "initial_table_source", "enable_initial_table_layout", "initial_table_layout", "enable_initial_table_sources", "initial_table_sources")
    from .initialdiscards import normalize_initial_discards
    try:
        settings["initial_discard_piles"] = normalize_initial_discards(settings["enable_initial_discard_piles"],
            settings["initial_discard_piles"], settings["shared_discard_pile_count"])
    except ValueError as error:
        invalid(str(error), "initial_discard_piles")
    from .initialhands import normalize_initial_hand_counts
    try:
        settings["initial_hand_counts"] = normalize_initial_hand_counts(settings["enable_individual_initial_hands"],
            settings["initial_hand_counts"], settings["num_players"])
    except ValueError as error:
        invalid(str(error), "enable_individual_initial_hands", "initial_hand_counts")
    from .startingplayer import validate_starting_player
    try:
        validate_starting_player(settings["starting_player_mode"], settings["starting_player_index"], settings["num_players"])
    except ValueError as error:
        invalid(str(error), "starting_player_mode", "starting_player_index")
    from .turnplaylimit import validate_turn_play_limit, normalize_individual_play_limits, validate_draw_before_play
    try:
        validate_draw_before_play(settings["require_draw_minimum_before_play"])
        validate_turn_play_limit(settings["enable_turn_play_limit"], settings["turn_play_limit"])
        settings["individual_play_limits"] = normalize_individual_play_limits(settings["enable_individual_play_limits"],
            settings["individual_play_limits"], settings["num_players"])
    except ValueError as error:
        invalid(str(error), "enable_turn_play_limit", "turn_play_limit", "enable_individual_play_limits", "individual_play_limits", "require_draw_minimum_before_play")
    from .turndrawlimit import validate_turn_draw_limit, normalize_individual_draw_limits, validate_draw_after_play
    try:
        validate_draw_after_play(settings["block_draw_after_play"])
        validate_turn_draw_limit(settings["enable_turn_draw_limit"], settings["turn_draw_limit"])
        settings["individual_draw_limits"] = normalize_individual_draw_limits(settings["enable_individual_draw_limits"],
            settings["individual_draw_limits"], settings["num_players"])
    except ValueError as error:
        invalid(str(error), "enable_turn_draw_limit", "turn_draw_limit", "enable_individual_draw_limits", "individual_draw_limits", "block_draw_after_play")
    from .turndrawminimum import validate_draw_bounds, validate_empty_draw_waiver, normalize_individual_draw_minimums
    try:
        validate_empty_draw_waiver(settings["waive_draw_minimum_when_empty"])
        settings["individual_draw_minimums"] = normalize_individual_draw_minimums(settings["enable_individual_draw_minimums"],
            settings["individual_draw_minimums"], settings["num_players"])
        validate_draw_bounds(settings["enable_turn_draw_minimum"], settings["turn_draw_minimum"],
            settings["enable_turn_draw_limit"], settings["turn_draw_limit"],
            settings["enable_individual_draw_limits"], settings["individual_draw_limits"], settings["num_players"],
            settings["enable_individual_draw_minimums"], settings["individual_draw_minimums"])
    except ValueError as error:
        invalid(str(error), "enable_turn_draw_minimum", "turn_draw_minimum", "turn_draw_limit", "individual_draw_limits", "waive_draw_minimum_when_empty", "enable_individual_draw_minimums", "individual_draw_minimums")
    from .handlimit import validate_end_turn_hand_limit, normalize_individual_hand_limits
    try:
        validate_end_turn_hand_limit(settings["enable_end_turn_hand_limit"], settings["end_turn_hand_limit"])
        settings["individual_hand_limits"] = normalize_individual_hand_limits(settings["enable_individual_hand_limits"],
            settings["individual_hand_limits"], settings["num_players"])
    except ValueError as error:
        invalid(str(error), "enable_end_turn_hand_limit", "end_turn_hand_limit", "enable_individual_hand_limits", "individual_hand_limits")
    from .initialhands import validate_starter_extra_cards
    try:
        validate_starter_extra_cards(settings["starting_player_extra_cards"])
    except ValueError as error:
        invalid(str(error), "starting_player_extra_cards")
    from .secretroles import normalize_secret_role_setup
    try:
        settings["secret_role_setup"] = normalize_secret_role_setup(settings["secret_role_setup"], count)
    except ValueError as error:
        invalid(str(error), "secret_role_setup")
    args = {key: value for key, value in settings.items() if key in params}
    args.update(deck_path=resolve_deck_path(settings["deck_path"]),
                player_names=settings["player_names"] if settings["use_custom_player_names"] else None,
                score_enabled=settings["enable_score_counter"])
    # Older settings may have no explicit team assignments yet.
    args["player_teams"] = settings["player_teams"] or None
    args["dealer_players"] = settings["dealer_players"] or None
    try:
        game = create_configured_game(args)
    except (OSError, ValueError) as error:
        # All non-deck constructor constraints are checked above.
        raise SettingsValidationError(str(error), "deck_path") from error
    if not game.enable_individual_initial_hands and not game.deal_starting_hands_from_piles and not deck_capacity(game.deck, settings["num_players"], settings["cards_per_player"]).sufficient:
        invalid("The deck is too small for these settings.", "cards_per_player")
    from .drawpilesetup import starting_card_requirement
    try:
        required = starting_card_requirement(game, settings["cards_per_player"])
    except ValueError as error:
        invalid(str(error), "initial_hand_sources", "draw_pile_setup", "initial_personal_piles", "enable_initial_table_cards", "initial_table_card_count", "initial_table_source", "enable_initial_table_layout", "initial_table_layout", "enable_initial_table_sources", "initial_table_sources", "initial_discard_piles", "initial_hand_counts", "starting_player_extra_cards")
    if required > len(game.deck.flat_deck):
        invalid("Not enough cards for starting hands and configured piles.", "draw_pile_setup", "cards_per_player", "initial_personal_piles", "initial_table_card_count", "initial_discard_piles", "initial_hand_counts", "starting_player_extra_cards")
    return settings, game


def validate_settings(values):
    settings, _game = validate_settings_and_game(values)
    return settings



def recover_settings(values, *, structure_only=False):
    """Skip invalid imported fields and return (valid settings, warning details).

    Direct form editing stays strict. Importers explicitly choose this tolerant
    path and must display its warnings. Unrelated valid fields are preserved.
    """
    candidate = copy.deepcopy(values)
    details = []
    validate = validate_structure if structure_only else validate_settings
    for _ in range(len(DEFAULT_SETTINGS) * 2):
        try:
            return validate(candidate), details
        except SettingsValidationError as error:
            if not error.fields:
                raise
            changed = False
            for key in error.fields:
                replacement = copy.deepcopy(DEFAULT_SETTINGS[key])
                count = candidate.get("num_players", DEFAULT_SETTINGS["num_players"])
                if key == "player_names" and candidate.get("use_custom_player_names"):
                    replacement = [f"Player{i + 1}" for i in range(count)]
                elif key == "personal_pile_counts" and candidate.get("unequal_personal_piles"):
                    replacement = [candidate.get("personal_pile_count", 1)] * count
                elif key == "score_warning":
                    replacement = min(DEFAULT_SETTINGS[key], candidate.get("target_score", 100) - 1)
                elif key == "cards_per_player" and candidate.get(key) == replacement:
                    # Even the normal starting hand may exceed a small valid deck.
                    replacement = 0
                if candidate.get(key) != replacement or type(candidate.get(key)) is not type(replacement):
                    candidate[key] = replacement
                    details.append(f"{key}: {error} Replacement: {replacement!r}.")
                    changed = True
            if not changed:
                raise
    raise ValueError("Could not recover a valid settings configuration.")
