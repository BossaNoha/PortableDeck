"""Shared construction/start operations for new and restarted sessions."""
import copy
import inspect


def create_configured_game(parameters):
    from .game import Game
    return Game(**copy.deepcopy(parameters))


def start_prepared_game(game, cards_per_player, configuration_info, *, starting_player_override=None):
    game.configuration_info = copy.deepcopy(configuration_info)
    if starting_player_override is None:
        game.start(cards_per_player)
    else:
        game.start(cards_per_player, starting_player_override=starting_player_override)
    return game


def configured_game_parameters(game):
    """Reconstruct the original setup from embedded rules and card definitions."""
    from .game import Game
    aliases = {"num_players": len(game.players), "deck_path": game.deck,
               "player_names": [player.name for player in game.players]}
    return {name: aliases[name] if name in aliases else getattr(game, name)
            for name in inspect.signature(Game).parameters}


def restart_game(game, keep_scores=False):
    """Recreate current rules, independently of app settings or any interface."""
    restarted = create_configured_game(configured_game_parameters(game))
    if not game.reset_chip_accounts_on_restart:
        restarted.chip_balances = game.chip_balances.copy()
        restarted.chip_pot = game.chip_pot
    from .startingplayer import restart_starting_player
    start_prepared_game(restarted, game.cards_per_player, game.configuration_info,
                        starting_player_override=restart_starting_player(game))
    # Configured piles were freshly populated by start; retain other runtime
    # pile identities as empty until they have their own initial setup rules.
    piles = restarted.draw_piles.snapshot()
    known = {pile["id"] for pile in piles}
    for pile in game.draw_piles.snapshot():
        if pile["id"] == "main":
            piles[0] = pile
        elif pile["id"] not in known:
            piles.append({**pile, "cards": []})
    restarted.draw_piles.restore(piles)
    if keep_scores:
        restarted.scores = game.scores.copy()
        restarted.team_scores = game.team_scores.copy()
    return restarted
