import copy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from portable_deck.core.deck import Deck
from portable_deck.core.game import Game
from portable_deck.core.gamesession import export_session,restore_session
from portable_deck.core.rulesoverview import build_rules_overview,format_rules_overview
from portable_deck.core.settingsvalidation import validate_settings
from portable_deck.app.newgame import create_game
from portable_deck.app.sessionstorage import save_session,load_session
from portable_deck.app.settingspresets import save_preset,load_preset
from portable_deck.cli import main


class StartingPlayerRotationTests(unittest.TestCase):
    def game(self, players=3, **options):
        return Game(players,Deck.from_definition({'types':['Test'],'cards':[list(range(1,21))]},path='embedded.json'),
                    rotate_starting_player_on_restart=options.pop('rotate_starting_player_on_restart',True),
                    enable_undo=True,**options)

    def test_default_first_starter_rotates_and_wraps_without_changing_rule(self):
        game=self.game();game.start(1)
        for expected in (1,2,0,1):
            original=copy.deepcopy(game.capture_undo_state())
            restarted=game.restart()
            self.assertEqual((restarted.current_player_index,restarted.round_start_player_index),(expected,expected))
            self.assertEqual(restarted.starting_player_mode,'first')
            self.assertTrue(restarted.rotate_starting_player_on_restart)
            self.assertEqual([len(p.hand) for p in restarted.players],[1,1,1])
            self.assertEqual(game.capture_undo_state(),original)
            self.assertEqual(restarted.history[0]['player'],restarted.players[expected].name)
            game=restarted

    def test_rotation_uses_previous_starter_not_current_turn_or_direction(self):
        game=self.game(starting_player_mode='chosen',starting_player_index=1)
        game.start(0);game.finish_turn();game.turn_direction=-1;game.left_players=[2]
        restarted=game.restart()
        self.assertEqual(restarted.current_player_index,2)
        self.assertEqual(restarted.left_players,[])
        self.assertEqual(restarted.turn_direction,1)
        self.assertEqual(restarted.starting_player_mode,'chosen')
        self.assertEqual(restarted.starting_player_index,1)

    def test_random_first_start_then_rotation_does_not_reroll(self):
        game=self.game(starting_player_mode='random')
        with patch('portable_deck.core.startingplayer.random.choice',return_value=2): game.start(1)
        with patch('portable_deck.core.startingplayer.random.choice',side_effect=AssertionError('Restart rerolled')):
            restarted=game.restart()
        self.assertEqual(restarted.current_player_index,0)
        self.assertEqual(restarted.starting_player_mode,'random')
        self.assertEqual(restarted.round_start_player_index,0)

    def test_disabled_rotation_keeps_existing_chosen_and_random_behavior(self):
        game=self.game(rotate_starting_player_on_restart=False,starting_player_mode='chosen',starting_player_index=1)
        game.start(0)
        self.assertEqual(game.restart().current_player_index,1)
        game=self.game(rotate_starting_player_on_restart=False,starting_player_mode='random')
        with patch('portable_deck.core.startingplayer.random.choice',side_effect=[0,2]):
            game.start(0)
            self.assertEqual(game.restart().current_player_index,2)

    def test_rotated_round_boundary_waits_for_full_cycle(self):
        game=self.game(clear_table_on_round_end=True,enable_initial_table_cards=True,initial_table_card_count=1)
        game.start(0);game=game.restart()
        self.assertEqual(game.current_player_index,1)
        self.assertEqual(game.finish_turn(),(False,0))
        self.assertEqual(game.finish_turn(),(False,0))
        self.assertEqual(game.finish_turn(),(True,1))
        self.assertEqual(game.current_player_index,1)

    def test_save_load_undo_and_restart_use_saved_original_starter(self):
        game=self.game(starting_player_mode='chosen',starting_player_index=1)
        game.start(1);game=game.restart()
        self.assertEqual(game.round_start_player_index,2)
        self.assertTrue(game.session.execute('end_turn').success)
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'save.json';save_session(game,path);loaded=load_session(Game,path)
        self.assertTrue(loaded.rotate_starting_player_on_restart)
        self.assertEqual((loaded.current_player_index,loaded.round_start_player_index),(0,2))
        self.assertTrue(loaded.session.undo())
        self.assertEqual(loaded.current_player_index,2)
        self.assertEqual(loaded.restart().current_player_index,0)
        state=export_session(game);del state['rotate_starting_player_on_restart']
        legacy=restore_session(Game,state)
        self.assertFalse(legacy.rotate_starting_player_on_restart)
        self.assertEqual(legacy.restart().current_player_index,1)

    def test_score_chip_and_initial_layout_rules_survive_rotation(self):
        game=self.game(enable_chip_accounts=True,reset_chip_accounts_on_restart=False,
                       score_enabled=True,enable_initial_discard_piles=True,
                       initial_discard_piles=[dict(pile=0,count=2,source='main')])
        game.start(1);game.scores=[1,2,3];game.chip_balances=[10,20,30];game.chip_pot=5
        restarted=game.restart(keep_scores=True)
        self.assertEqual(restarted.current_player_index,1)
        self.assertEqual(restarted.scores,[1,2,3])
        self.assertEqual(restarted.chip_balances,[10,20,30])
        self.assertEqual(restarted.chip_pot,5)
        self.assertEqual(len(restarted.discard_pile),2)
        self.assertEqual([len(p.hand) for p in restarted.players],[1,1,1])

    def test_preset_validation_overview_and_single_player(self):
        values=dict(num_players=3,cards_per_player=1,rotate_starting_player_on_restart=True)
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'preset.json';saved=save_preset(path,values);settings=load_preset(path,saved).settings
        game=create_game(settings)
        self.assertEqual(game.restart().current_player_index,1)
        self.assertIn('Rotate starting player to the next seat',format_rules_overview(build_rules_overview(game)))
        with self.assertRaises(ValueError): validate_settings(dict(values,rotate_starting_player_on_restart=1))
        with self.assertRaises(ValueError): self.game(rotate_starting_player_on_restart=1)
        game=self.game(players=1);game.start(0)
        self.assertEqual(game.restart().current_player_index,0)

    def test_bad_override_rejected_before_shuffle(self):
        for override in (True,-1,3):
            game=self.game()
            before=game.capture_undo_state()
            with patch.object(game.deck,'shuffle') as shuffle:
                with self.assertRaises(ValueError): game.start(1,starting_player_override=override)
            shuffle.assert_not_called()
            self.assertEqual(game.capture_undo_state(),before)

    def test_cli_passes_rotation_rule_without_tk(self):
        with patch('portable_deck.cli.run_cli',return_value=0) as run:
            main(['--players','3','--hand','0','--starting-player','2','--rotate-starting-player-on-restart'])
        game=run.call_args.args[0]
        self.assertTrue(game.rotate_starting_player_on_restart)
        self.assertEqual(game.restart().current_player_index,2)
        script=("import sys;from portable_deck.cli import main;"
                "main(['--players','3','--hand','0','--rotate-starting-player-on-restart','--json']);"
                "assert 'tkinter' not in sys.modules")
        result=subprocess.run([sys.executable,'-B','-c',script],input='quit\n',capture_output=True,text=True,
                              timeout=30,cwd=Path(__file__).resolve().parents[2])
        self.assertEqual(result.returncode,0,result.stderr)
