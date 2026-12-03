import copy
import io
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
from portable_deck.core.settingsvalidation import validate_settings,recover_settings
from portable_deck.app.newgame import create_game
from portable_deck.app.sessionstorage import save_session,load_session
from portable_deck.app.settingspresets import save_preset,load_preset
from portable_deck.cli import main


class StartingPlayerTests(unittest.TestCase):
    def game(self, **options):
        return Game(4,Deck.from_definition({'types':['Test'],'cards':[list(range(1,21))]},path='embedded.json'),
                    enable_undo=True,**options)

    def test_default_and_chosen_starter_leave_dealing_and_layout_unchanged(self):
        games=[self.game(),self.game(starting_player_mode='chosen',starting_player_index=2)]
        for game in games:
            with patch.object(game.deck,'shuffle'): game.start(2)
        self.assertEqual([p.hand for p in games[0].players],[p.hand for p in games[1].players])
        self.assertEqual(games[0].current_player_index,0)
        self.assertEqual(games[1].current_player_index,2)
        self.assertEqual(games[1].round_start_player_index,2)
        self.assertEqual(games[1].history[0]['player'],games[1].players[2].name)

    def test_random_starter_is_selected_only_on_successful_start(self):
        game=self.game(starting_player_mode='random')
        with patch('portable_deck.core.startingplayer.random.choice',return_value=3) as choose:
            game.start(1)
        choose.assert_called_once()
        self.assertEqual(list(choose.call_args.args[0]),[0,1,2,3])
        self.assertEqual(game.current_player_index,3)
        game=self.game(starting_player_mode='random')
        before=copy.deepcopy(game.capture_undo_state())
        with patch('portable_deck.core.startingplayer.random.choice') as choose,patch.object(game.deck,'shuffle') as shuffle:
            with self.assertRaises(ValueError): game.start(100)
        choose.assert_not_called();shuffle.assert_not_called()
        self.assertEqual(game.capture_undo_state(),before)

    def test_invalid_mode_or_index_is_rejected_before_mutation(self):
        for options in (dict(starting_player_mode='other'),dict(starting_player_mode=[]),
                        dict(starting_player_index=True),dict(starting_player_index=-1),dict(starting_player_index=4)):
            with self.assertRaises(ValueError): self.game(**options)
        game=self.game();game.starting_player_index=10
        with patch.object(game.deck,'shuffle') as shuffle:
            with self.assertRaises(ValueError): game.start(0)
        shuffle.assert_not_called()

    def test_round_completes_at_starter_instead_of_first_seat(self):
        game=self.game(starting_player_mode='chosen',starting_player_index=2,
                       clear_table_on_round_end=True,enable_initial_table_cards=True,initial_table_card_count=1)
        game.start(0)
        for current in (3,0,1):
            self.assertEqual(game.finish_turn(),(False,0))
            self.assertEqual(game.current_player_index,current)
            self.assertEqual(len(game.table_cards),1)
        self.assertEqual(game.finish_turn(),(True,1))
        self.assertEqual(game.current_player_index,2)
        self.assertFalse(game.table_cards)

    def test_skip_reverse_departure_and_manual_pass_use_starter_boundary(self):
        game=self.game(starting_player_mode='chosen',starting_player_index=2,
                       allow_skip_next_player=True,allow_choose_next_player=True)
        game.start(0)
        self.assertEqual(game.finish_turn(next_player=1),(False,0))
        self.assertEqual(game.finish_turn(skip_next=True),(True,0))
        self.assertEqual(game.current_player_index,3)
        game.turn_direction=-1
        self.assertEqual(game.finish_turn(),(False,0))
        self.assertEqual(game.current_player_index,2)
        self.assertEqual(game.finish_turn(),(True,0))
        game.turn_direction=1;game.current_player_index=1;game.left_players=[2]
        self.assertEqual(game.finish_turn(),(True,0))
        self.assertEqual(game.current_player_index,3)

    def test_save_load_undo_keep_current_turn_and_random_result(self):
        game=self.game(starting_player_mode='random')
        with patch('portable_deck.core.startingplayer.random.choice',return_value=2): game.start(1)
        self.assertTrue(game.session.execute('end_turn').success)
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'save.json';save_session(game,path)
            with patch('portable_deck.core.startingplayer.random.choice',side_effect=AssertionError('Load rerolled')):
                loaded=load_session(Game,path)
        self.assertEqual(loaded.current_player_index,3)
        self.assertEqual(loaded.round_start_player_index,2)
        self.assertTrue(loaded.session.undo())
        self.assertEqual(loaded.current_player_index,2)
        self.assertEqual(loaded.round_start_player_index,2)
        with patch('portable_deck.core.startingplayer.random.choice',return_value=1) as choose:
            restarted=loaded.restart()
        choose.assert_called_once()
        self.assertEqual((restarted.current_player_index,restarted.round_start_player_index),(1,1))

    def test_legacy_saves_and_bad_round_anchor(self):
        game=self.game();game.start(1);game.finish_turn()
        state=export_session(game)
        for key in ('starting_player_mode','starting_player_index','round_start_player_index'): del state[key]
        loaded=restore_session(Game,state)
        self.assertEqual(loaded.current_player_index,1)
        self.assertEqual(loaded.starting_player_mode,'first')
        self.assertEqual(loaded.round_start_player_index,0)
        for anchor in (True,-1,4):
            with self.assertRaises(ValueError): restore_session(Game,dict(state,round_start_player_index=anchor))

    def test_preset_validation_restart_and_overview(self):
        values=dict(num_players=4,cards_per_player=1,starting_player_mode='chosen',starting_player_index=2)
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'preset.json';saved=save_preset(path,values);settings=load_preset(path,saved).settings
        game=create_game(settings)
        self.assertEqual(game.current_player_index,2)
        game.finish_turn()
        self.assertEqual(game.restart().current_player_index,2)
        self.assertIn(f'Initial starter / round boundary: {game.players[2].name}',format_rules_overview(build_rules_overview(game)))
        with self.assertRaises(ValueError): validate_settings(dict(values,starting_player_index=10))
        recovered,_=recover_settings(dict(values,starting_player_index=10))
        self.assertEqual(recovered['starting_player_mode'],'first')

    def test_cli_chosen_random_and_invalid_selection(self):
        with patch('portable_deck.cli.run_cli',return_value=0) as run:
            main(['--players','4','--hand','0','--starting-player','3'])
        self.assertEqual(run.call_args.args[0].current_player_index,2)
        with patch('portable_deck.core.startingplayer.random.choice',return_value=1),patch('portable_deck.cli.run_cli',return_value=0) as run:
            main(['--players','4','--hand','0','--starting-player','random'])
        self.assertEqual(run.call_args.args[0].current_player_index,1)
        with patch('sys.stderr',new_callable=io.StringIO):
            with self.assertRaises(SystemExit): main(['--players','4','--starting-player','5'])
        script=("import sys;from portable_deck.cli import main;"
                "main(['--players','4','--hand','0','--starting-player','3','--json']);"
                "assert 'tkinter' not in sys.modules")
        result=subprocess.run([sys.executable,'-B','-c',script],input='quit\n',capture_output=True,text=True,
                              timeout=30,cwd=Path(__file__).resolve().parents[2])
        self.assertEqual(result.returncode,0,result.stderr)
