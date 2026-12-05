"""Read-only session rule data and text formatting for any interface."""
from dataclasses import dataclass
from pathlib import Path
from .interactions import INTERACTIONS


@dataclass(frozen=True)
class RuleEntry:
    key: str
    label: str
    value: str | int | bool | tuple[str, ...] = True
    suffix: str = ""


@dataclass(frozen=True)
class RuleSection:
    key: str
    title: str
    entries: tuple[RuleEntry, ...]


@dataclass(frozen=True)
class RulesOverview:
    configuration_name: str
    modified: bool | None
    sections: tuple[RuleSection, ...]


def build_rules_overview(game):
    """Build an independent snapshot of enabled rules from the live session."""
    g = game
    sections = [RuleSection("game", "Game", (
        RuleEntry("players", "Players", len(g.players)),
        RuleEntry("deck", "Deck", Path(g.deck.path).name),
        (RuleEntry("starting_hand", "Starting hands", tuple(
            f"{player.name}: {count}" for player, count in zip(g.players, g.initial_hand_counts)), " cards")
         if g.enable_individual_initial_hands else
         RuleEntry("starting_hand", "Starting hand", g.cards_per_player, " cards per player")),
    ))]

    def add(key, title, enabled, entries):
        if enabled:
            sections.append(RuleSection(key, title, tuple(entries) or (RuleEntry("enabled", "Enabled"),)))

    def flags(pairs):
        return [RuleEntry(attribute, label) for attribute, label in pairs if getattr(g, attribute, False)]

    add("draw_pile_setup", "Draw piles", g.enable_draw_pile_setup, [
        RuleEntry(f"draw_pile_{entry['id']}", entry["name"], entry["count"],
                  " initial cards; " + ("shared" if entry["owner"] is None else g.players[entry["owner"]].name))
        for entry in g.draw_pile_setup
    ])
    add("draw_pile_recycling", "Linked recycling", g.enable_linked_recycling, [
        RuleEntry(f"recycle_{pile_id}", pile_id,
                  ("Owner's personal discard " if link["personal"] else "Shared discard ") + str(link["pile_index"] + 1)
                  + ("; keep top discard card" if link.get("keep_top", False) else ""))
        for pile_id, link in g.draw_pile_recycling.items()
    ])
    add("hand_ordering", "Hand", g.allow_hand_reordering, [RuleEntry("allow_hand_reordering", "Move cards within your hand")])
    add("initial_table_sources", "Initial table card sources", g.enable_table and g.enable_initial_table_cards and g.enable_initial_table_sources,
        [RuleEntry(f"initial_table_source_{index}", f"Card {index + 1}", source)
         for index, source in enumerate(g.initial_table_sources)])
    add("initial_table_layout", "Initial table layout", g.enable_table and g.enable_initial_table_cards and g.enable_initial_table_layout,
        [RuleEntry(f"initial_table_slot_{index}", f"Card {index + 1}",
                   f"Row {entry['position'][0] + 1}, column {entry['position'][1] + 1}; " + ("face up" if entry["face_up"] else "face down"))
         for index, entry in enumerate(g.initial_table_layout)])
    turn_rules = []
    if g.starting_player_mode != "first":
        turn_rules.extend([
            RuleEntry("starting_player_mode", "Starting player selection", g.starting_player_mode),
            RuleEntry("round_start_player", "Initial starter / round boundary", g.players[g.round_start_player_index].name),
        ])
    if g.starting_player_extra_cards:
        turn_rules.append(RuleEntry("starting_player_extra_cards", "Extra initial cards for the starter", g.starting_player_extra_cards))
    if g.rotate_starting_player_on_restart:
        turn_rules.append(RuleEntry("rotate_starting_player_on_restart", "Rotate starting player to the next seat on restart"))
    if g.enable_turn_draw_minimum:
        turn_rules.append(RuleEntry("turn_draw_minimum", "Minimum cards drawn before ending turn", g.turn_draw_minimum))
    if g.enable_turn_draw_minimum and g.enable_individual_draw_minimums:
        from .turndrawminimum import effective_turn_draw_minimum
        turn_rules.append(RuleEntry("individual_draw_minimums", "Individual draw minimums", tuple(
            f"{player.name}: {effective_turn_draw_minimum(g, index)}" for index, player in enumerate(g.players))))
    if g.enable_turn_draw_minimum and g.waive_draw_minimum_when_empty:
        turn_rules.append(RuleEntry("waive_draw_minimum_when_empty", "Waive draw minimum when no reachable draw supply remains"))
    if g.enable_turn_draw_minimum and g.require_draw_minimum_before_play:
        turn_rules.append(RuleEntry("require_draw_minimum_before_play", "Meet turn draw minimum before playing cards"))
    if g.block_draw_after_play:
        turn_rules.append(RuleEntry("block_draw_after_play", "No drawing after playing a card; meet any draw minimum before playing"))
    if g.enable_turn_play_limit:
        turn_rules.append(RuleEntry("turn_play_limit", "Maximum cards played per turn", g.turn_play_limit))
    if g.enable_turn_play_limit and g.enable_individual_play_limits:
        from .turnplaylimit import effective_turn_play_limit
        turn_rules.append(RuleEntry("individual_play_limits", "Individual play limits", tuple(
            f"{player.name}: {effective_turn_play_limit(g, index)}" for index, player in enumerate(g.players))))
    if g.enable_turn_draw_limit:
        turn_rules.append(RuleEntry("turn_draw_limit", "Maximum cards drawn per turn", g.turn_draw_limit))
    if g.enable_turn_draw_limit and g.enable_individual_draw_limits:
        from .turndrawlimit import effective_turn_draw_limit
        turn_rules.append(RuleEntry("individual_draw_limits", "Individual draw limits", tuple(
            f"{player.name}: {effective_turn_draw_limit(g, index)}" for index, player in enumerate(g.players))))
    if g.enable_end_turn_hand_limit:
        turn_rules.append(RuleEntry("end_turn_hand_limit", "Maximum hand size when ending the turn", g.end_turn_hand_limit))
    if g.enable_end_turn_hand_limit and g.enable_individual_hand_limits:
        from .handlimit import effective_end_turn_hand_limit
        turn_rules.append(RuleEntry("individual_hand_limits", "Individual hand limits", tuple(
            f"{player.name}: {effective_end_turn_hand_limit(g, index)}" for index, player in enumerate(g.players))))
    if g.allow_skip_next_player:
        turn_rules.append(RuleEntry("allow_skip_next_player", "End the turn and skip the next active player"))
    if g.allow_choose_next_player:
        turn_rules.extend([
            RuleEntry("allow_choose_next_player", "Choose any active player for the next turn"),
            RuleEntry("manual_handoff", "Manual handoff does not end the round or clear the table"),
        ])
    if g.allow_reverse_turn_order:
        turn_rules.extend([
            RuleEntry("allow_reverse_turn_order", "Reverse the order without ending the current turn"),
            RuleEntry("turn_direction", "Current direction", "forward" if g.turn_direction == 1 else "reverse"),
        ])
    add("turn_order", "Turn order", bool(turn_rules), turn_rules)

    scoring = flags((("allow_custom_score_changes", "Custom whole-number score changes"),
                     ("allow_reduce_score", "Reduce score"),
        ("require_point_confirmation", "Other players approve score changes"),
        ("share_team_score", "Shared score within team"), ("enable_team_score", "Separate team score")))
    if g.enable_target_score:
        scoring.append(RuleEntry("target_score", "Target score", g.target_score))
        if g.enable_score_warning:
            scoring.append(RuleEntry("score_warning", "Score warning", g.score_warning))
    add("scoring", "Scoring", g.score_enabled, scoring)
    add("chips", "Chip accounts", g.enable_chip_accounts, [
        RuleEntry("starting_balance", "Starting balance", g.starting_balance),
        RuleEntry("minimum_bet", "Minimum bet", g.minimum_bet),
        RuleEntry("restart", "Restart", "reset balances and pot" if g.reset_chip_accounts_on_restart else "keep balances and pot")
    ] + flags((("allow_partial_pot_withdrawal", "Partial pot withdrawals"),
               ("allow_split_pot", "Split pot with custom amounts"),
               ("share_team_chips", "Shared chips within team"),
               ("require_pot_withdrawal_confirmation", "Other players approve pot withdrawal"))))
    table = flags((("allow_take_from_table", "Take table cards into hand"),
        ("allow_move_table_card_to_discard", "Discard table cards"),
        ("allow_manual_table_cleanup", "Manual table cleanup"),
        ("clear_table_on_round_end", "Clear table at round end"),
        ("allow_play_multiple_cards", "Play multiple hand cards at once"),
        ("allow_take_multiple_cards", "Take multiple table cards into hand at once"),
        ("allow_discard_multiple_table_cards", "Discard multiple table cards at once"),
        ("allow_positioned_play", "Play at selected positions"),
        ("allow_move_cards_on_table", "Move cards between positions"),
        ("allow_play_in_front_of_players", "Cards in front of players"),
        ("allow_face_down_table_cards", "Play cards face down"),
        ("allow_move_table_sequences", "Move face-up sequences")))
    if g.enable_table_limits:
        if g.limit_table_rows:
            table.append(RuleEntry("max_table_rows", "Maximum rows", g.max_table_rows))
        if g.limit_table_columns:
            table.append(RuleEntry("max_table_columns", "Maximum columns", g.max_table_columns))
    if g.allow_positioned_play:
        table.append(RuleEntry("occupied_slot_action", "Occupied position", g.occupied_slot_action))
    add("table", "Table", g.enable_table, table)
    discard = [RuleEntry("shared_piles", "Shared piles", len(g.discard_piles))]
    if g.allow_discard_multiple_cards:
        discard.append(RuleEntry("allow_discard_multiple_cards", "Discard multiple hand cards at once"))
    if g.allow_draw_from_discard:
        discard.append(RuleEntry("draw_from_discard", "Draw from discard", "any card" if g.draw_from_discard_mode == "any" else "top card"))
    if g.allow_recycle_discard_to_deck:
        discard.append(RuleEntry("recycle", "Recycle discard when draw deck is empty"))
    add("discard", "Discard pile", g.enable_discard_pile, discard)
    access_labels = {"none": "Nobody", "owner": "Owner only", "team": "Team", "everyone": "Everyone",
        "team_dealer": "Team + Dealer", "dealer_only": "Dealer only", "owner_dealer": "Owner + Dealer",
        "everyone_but_owner": "Everyone but owner", "team_but_member": "Team but member"}
    personal = flags((("enable_team_pile_access", "Team access enabled"), ("enable_dealer_pile_access", "Dealer access enabled")))
    if g.allow_discard_personal_cards:
        personal.append(RuleEntry("discard_personal_cards", "Discard selected personal-pile cards"))
    if g.allow_discard_whole_personal_pile:
        personal.append(RuleEntry("discard_whole_personal_pile", "Discard whole personal piles"))
    if g.allow_take_personal_cards:
        personal.append(RuleEntry("take_personal_cards", "Take selected personal-pile cards into hand"))
    if g.allow_take_whole_personal_pile:
        personal.append(RuleEntry("take_whole_personal_pile", "Take whole personal piles into hand"))
    if g.allow_transfer_personal_cards:
        personal.append(RuleEntry("transfer_personal_cards", "Transfer selected cards between personal piles"))
    if g.allow_transfer_personal_piles:
        personal.append(RuleEntry("transfer_personal_pile", "Transfer whole personal piles"))
    for owner, player in enumerate(g.players):
        for index, rule in enumerate(g.personal_pile_settings[owner]):
            order = ("Not ordered" if not rule["ordered"] else
                f"By size: {rule['size_order']}" if rule["order_by"] == "size" else f"By time: new card at {rule['new_card']}")
            access = access_labels.get(rule["access"], rule["access"])
            visibility = rule.get("visibility", "public")
            if "viewers" in rule:
                visibility += ", selected viewers"
            personal.append(RuleEntry(f"pile_{owner}_{index}", f"{player.name} / {g.personal_pile_name(owner, index)}",
                f"{access}; {order}; Visibility: {visibility}"))
    add("personal_piles", "Personal piles on table", g.enable_table and g.enable_personal_piles, personal)
    teams = []
    for team in g.teams:
        members = tuple(p.name for i, p in enumerate(g.players) if
            (g.player_is_dealer(i) if team["id"] == "dealer" else g.player_teams[i] == team["id"]))
        teams.append(RuleEntry(team["id"], team["name"], members or "No players assigned"))
    add("roles_teams", "Roles/teams", g.enable_roles_teams and (g.enable_teams or g.enable_dealer), teams)
    add("interactions", "Player interactions", g.enable_interactions,
        [RuleEntry(key, label) for key, label in INTERACTIONS.items() if g.interaction_allowed(key)])
    add("secret_roles", "Secret roles", bool(g.secret_role_setup),
        [RuleEntry("private_role_knowledge", "Random private roles and role-specific knowledge")])
    special = flags((
        ("allow_peek_hidden_slot", "Privately peek at a hidden slot"),
        ("allow_blind_swap", "Swap hidden slots blindly"),
        ("allow_disguised_swap", "Make a private exchange"),
        ("allow_insert_private_draw", "Privately insert a hand card into a draw pile"),
        ("allow_secret_archive", "Archive cards privately and shuffle them into a draw pile"),
    ))
    if g.allow_new_deal:
        special.append(RuleEntry("new_deal", "New deal retaining match scores, chips and history"))
    if g.allow_bottom_draw_peek and g.allow_peek_draw_pile:
        special.append(RuleEntry("bottom_draw_peek", "Move privately peeked cards to the bottom"))
    if g.allow_reorder_draw_peek and g.allow_peek_draw_pile:
        special.append(RuleEntry("reorder_draw_peek", "Reorder privately peeked top draw cards"))
    if g.allow_search_draw_pile:
        special.append(RuleEntry("search_draw_pile", "Privately search a draw pile and take a chosen card"))
    if g.allow_peek_draw_pile:
        special.append(RuleEntry("peek_draw_pile", "Private peek at top draw cards"))
    if g.allow_shared_offer:
        special.append(RuleEntry("shared_offer", "Reveal a shared offer; each active player chooses one card"))
    if g.allow_deal_cards and g.allow_choose_deal_recipients and g.allow_individual_deal_counts:
        special.append(RuleEntry("allow_individual_deal_counts", "Individual card counts for deal recipients"))
    if g.allow_deal_cards and g.allow_choose_deal_recipients:
        special.append(RuleEntry("allow_choose_deal_recipients", "Choose active recipients for fixed-count dealing"))
    if g.allow_deal_cards:
        special.append(RuleEntry("deal_cards", "Deal cards to all active players"))
    if g.allow_deal_to_hand_size and g.allow_individual_deal_targets:
        special.append(RuleEntry("allow_individual_deal_targets", "Individual targets when filling active hands"))
    if g.allow_deal_to_hand_size:
        special.append(RuleEntry("deal_to_hand_size", "Deal active hands up to a chosen size"))
    if g.allow_reveal_to_table and g.allow_reveal_multiple_cards:
        special.append(RuleEntry("reveal_many_to_table", "Reveal multiple top draw cards onto the table"))
    if g.allow_return_personal_cards:
        special.append(RuleEntry("return_personal_cards", "Return selected personal-pile cards to a draw pile"))
    if g.allow_return_table_cards:
        special.append(RuleEntry("return_table_cards", "Return selected table cards to a draw pile"))
    if g.allow_draw_random_cards:
        special.append(RuleEntry("draw_random_cards", "Draw random cards without shuffling the remaining draw pile"))
    if g.allow_draw_from_bottom:
        special.append(RuleEntry("draw_from_bottom", "Draw cards from the bottom of the selected draw pile"))
    if g.allow_transfer_draw_cards:
        special.append(RuleEntry("transfer_draw_cards", "Transfer top cards between accessible draw piles"))
    if g.allow_deal_draw_to_personal_pile:
        special.append(RuleEntry("deal_draw_to_personal_pile", "Deal top draw cards directly to a personal pile"))
    if g.allow_discard_draw_cards:
        special.append(RuleEntry("discard_draw_cards", "Move top draw cards directly to a discard pile"))
    if g.allow_place_draw_face_down:
        special.append(RuleEntry("place_draw_face_down", "Place top draw cards face down on the table"))
    if g.allow_reveal_to_table:
        special.append(RuleEntry("reveal_to_table", "Reveal top draw card onto the table"))
    if g.allow_draw_to_hand_size:
        special.append(RuleEntry("draw_to_hand_size", "Draw to a chosen hand size"))
    if g.allow_draw_multiple_cards:
        special.append(RuleEntry("draw_cards", "Draw multiple cards at once"))
    if g.allow_shuffle_draw_deck:
        special.append(RuleEntry("shuffle_draw_deck", "Shuffle remaining draw deck"))
    if g.allow_insert_draw_deck:
        special.append(RuleEntry("insert_draw", "Place selected card in draw deck"))
    if g.allow_insert_discard_pile and g.enable_discard_pile:
        special.append(RuleEntry("insert_discard", "Place selected card in discard pile"))
    add("special_actions", "Special actions", g.enable_special_actions, special)
    flipping = []
    if g.allow_flip_hand:
        flipping.append(RuleEntry("flip_hand", "Flip hand cards (reveals them to others)"))
    if g.can_flip_table_cards():
        flipping.append(RuleEntry("flip_table", "Flip cards in front of players" if g.allow_play_in_front_of_players else "Flip table cards"))
    add("flipping", "Flipping cards", g.enable_flipping, flipping)
    visibility = []
    names = {team["id"]: team["name"] for team in g.teams}
    for owner, rule in enumerate(g.cards_visibility):
        viewers = tuple(g.players[i].name for i in rule["players"]) + tuple(
            names[team] for team in rule["teams"] if g.enable_roles_teams and team in names)
        visibility.append(RuleEntry(f"hand_{owner}", f"{g.players[owner].name}'s hand visible to", viewers or "Nobody"))
    add("visibility", "Cards visibility", g.enable_cards_visibility, visibility)
    leaving = []
    if g.enable_player_leaving:
        rule = g.leave_conditions
        if rule["own_score"] and g.score_enabled and g.enable_target_score:
            leaving.append(RuleEntry("own_score", f"Player reaches {rule['own_score_at']} score"))
        if rule["opponent_score"] and g.score_enabled and g.enable_target_score:
            leaving.append(RuleEntry("opponent_score", f"Opponent reaches {rule['opponent_score_at']} score"))
        if rule["no_chips"] and g.enable_chip_accounts:
            leaving.append(RuleEntry("no_chips", "Player runs out of chips"))
        if leaving:
            leaving.insert(0, RuleEntry("match", "Leave after", "all conditions" if rule["match"] == "all" else "at least one condition"))
        else:
            leaving.append(RuleEntry("any_time", "Leaving allowed at any time"))
    if g.enable_player_return:
        leaving.append(RuleEntry("return", "Departed players may return"))
    add("leaving", "Leaving game", g.enable_player_leaving or g.enable_player_return, leaving)
    info = g.configuration_info
    return RulesOverview(info.get("name", "Unknown"), info.get("modified"), tuple(sections))


def format_rule_entry(entry):
    if entry.value is True:
        return entry.label
    value = ", ".join(entry.value) if isinstance(entry.value, tuple) else str(entry.value)
    return f"{entry.label}: {value}{entry.suffix}"


def configuration_summary(overview):
    modified = {True: "Yes", False: "No"}.get(overview.modified, "Unknown")
    return f"Configuration: {overview.configuration_name}   |   Modified preset: {modified}"


def format_rules_overview(overview):
    """Plain text output suitable for a CLI, copying or an export."""
    blocks = [configuration_summary(overview)]
    for section in overview.sections:
        blocks.append(section.title + "\n" + "\n".join("- " + format_rule_entry(entry) for entry in section.entries))
    return "\n\n".join(blocks)


def session_rule_sections(game):
    """Compatibility adapter for clients expecting title/lines pairs."""
    return [(section.title, [format_rule_entry(entry) for entry in section.entries])
            for section in build_rules_overview(game).sections]
