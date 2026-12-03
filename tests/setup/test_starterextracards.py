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
from portable_deck.core.settingsvalidation import validate_settings
from portable_deck.app.deckcheck import check_deck
from portable_deck.app.newgame import create_game
from portable_deck.app.sessionstorage import save_session,load_session
from portable_deck.app.settingspresets import save_preset,load_preset
from portable_deck.cli import main


class StarterExtraCardTests(unittest.TestCase):
    def game(self, **options):
        return Game(3,Deck.from_definition({'types':['Test'],'cards':[list(range(1,13))]},path='embedded.json'),
                    starting_player_extra_cards=options.pop('starting_player_extra_cards',1),enable_undo=True,**options)

    def test_bonus_is_part_of_round_robin_hand_size(self):
        game=self.game()
        with patch.object(game.deck,'shuffle'): game.start(2)
        self.assertEqual([p.hand for p in game.players],[['1 of Test','4 of Test','7 of Test'],
                                                                      ['2 of Test','5 of Test'],['3 of Test','6 of Test']])
        self.assertEqual(game.current_player_index,0)
        self.assertEqual(len(game.deck.flat_deck),5)
        game=self.game(starting_player_extra_cards=0);game.start(2)
        self.assertEqual([len(p.hand) for p in game.players],[2,2,2])

    def test_chosen_starter_adds_to_individual_count_including_zero(self):
        counts=[1,0,3]
        game=self.game(starting_player_mode='chosen',starting_player_index=1,starting_player_extra_cards=2,
                       enable_individual_initial_hands=True,initial_hand_counts=counts)
        game.start(100)
        self.assertEqual([len(p.hand) for p in game.players],[1,2,3])
        self.assertEqual(game.initial_hand_counts,counts)
        self.assertEqual(game.current_player_index,1)

    def test_random_bonus_uses_winners_owned_source_once(self):
        game=self.game(starting_player_mode='random',enable_draw_pile_setup=True,
                       draw_pile_setup=[dict(id=f'p{i}',name=f'P{i}',owner=i,count=2) for i in range(3)],
                       deal_starting_hands_from_piles=True,initial_hand_sources=['p0','p1','p2'])
        with patch('portable_deck.core.startingplayer.random.choice',return_value=1) as choose:
            game.start(1)
        choose.assert_called_once()
        self.assertEqual([len(p.hand) for p in game.players],[1,2,1])
        self.assertEqual([len(game.draw_piles.get(f'p{i}').cards) for i in range(3)],[1,0,1])
        self.assertEqual(game.current_player_index,1)

    def test_random_capacity_covers_every_candidate_without_drawing(self):
        game=self.game(starting_player_mode='random',enable_draw_pile_setup=True,
                       draw_pile_setup=[dict(id='p1',name='P1',owner=1,count=1)],
                       deal_starting_hands_from_piles=True,initial_hand_sources=['main','p1','main'])
        before=copy.deepcopy(game.capture_undo_state())
        with patch('portable_deck.core.startingplayer.random.choice') as choose,patch.object(game.deck,'shuffle') as shuffle:
            with self.assertRaises(ValueError): game.start(1)
        choose.assert_not_called();shuffle.assert_not_called()
        self.assertEqual(game.capture_undo_state(),before)

    def test_shared_source_reserves_only_one_bonus_for_random_start(self):
        game=self.game(starting_player_mode='random',enable_draw_pile_setup=True,
                       draw_pile_setup=[dict(id='shared',name='Shared',owner=None,count=4)],
                       deal_starting_hands_from_piles=True,initial_hand_sources=['shared']*3)
        with patch('portable_deck.core.startingplayer.random.choice',return_value=2): game.start(1)
        self.assertEqual([len(p.hand) for p in game.players],[1,1,2])
        self.assertFalse(game.draw_piles.get('shared').cards)

    def test_bonus_shares_capacity_with_other_setup_destinations(self):
        game=self.game(enable_personal_piles=True,enable_initial_personal_piles=True,
                       initial_personal_piles=[dict(owner=0,pile=0,count=2,source='main')],
                       enable_initial_table_cards=True,initial_table_card_count=2,
                       enable_initial_discard_piles=True,initial_discard_piles=[dict(pile=0,count=1,source='main')])
        game.start(2)
        self.assertFalse(game.deck.flat_deck)
        self.assertEqual([len(p.hand) for p in game.players],[3,2,2])
        bad=self.game(starting_player_extra_cards=10)
        with patch.object(bad.deck,'shuffle') as shuffle:
            with self.assertRaises(ValueError): bad.start(1)
        shuffle.assert_not_called()

    def test_bonus_follows_rotation_and_restart_validates_actual_next_source(self):
        game=self.game(rotate_starting_player_on_restart=True)
        game.start(1)
        for expected in (1,2,0):
            game=game.restart()
            self.assertEqual(game.current_player_index,expected)
            self.assertEqual([len(p.hand) for p in game.players],[2 if i==expected else 1 for i in range(3)])
        game=self.game(rotate_starting_player_on_restart=True,enable_draw_pile_setup=True,
                       draw_pile_setup=[dict(id='p1',name='P1',owner=1,count=1)],
                       deal_starting_hands_from_piles=True,initial_hand_sources=['main','p1','main'])
        game.start(1)
        before=copy.deepcopy(game.capture_undo_state())
        with patch('portable_deck.core.deck.Deck.shuffle') as shuffle:
            with self.assertRaises(ValueError): game.restart()
        shuffle.assert_not_called()
        self.assertEqual(game.capture_undo_state(),before)

    def test_save_load_undo_restart_and_legacy_default(self):
        game=self.game(starting_player_mode='chosen',starting_player_index=1)
        game.start(1);game.session.execute('draw_card')
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'save.json';save_session(game,path);loaded=load_session(Game,path)
        self.assertEqual([len(p.hand) for p in loaded.players],[1,3,1])
        self.assertTrue(loaded.session.undo())
        self.assertEqual([len(p.hand) for p in loaded.players],[1,2,1])
        self.assertEqual([len(p.hand) for p in loaded.restart().players],[1,2,1])
        state=export_session(game);del state['starting_player_extra_cards']
        legacy=restore_session(Game,state)
        self.assertEqual(legacy.starting_player_extra_cards,0)
        self.assertEqual([len(p.hand) for p in legacy.players],[1,3,1])

    def test_presets_check_and_rules_overview_include_bonus(self):
        values=dict(num_players=3,cards_per_player=1,starting_player_mode='random',starting_player_extra_cards=2)
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'preset.json';saved=save_preset(path,values);settings=load_preset(path,saved).settings
        with patch('portable_deck.core.startingplayer.random.choice',side_effect=AssertionError('Check drew starter')),patch(
                'portable_deck.core.drawpile.DrawPile.shuffle',side_effect=AssertionError('Check shuffled')):
            capacity=check_deck(settings['deck_path'],3,1,settings)
        self.assertEqual(capacity.required,5)
        game=create_game(settings)
        self.assertEqual(sum(len(p.hand) for p in game.players),5)
        self.assertIn('Extra initial cards for the starter: 2',format_rules_overview(build_rules_overview(game)))
        for value in (True,-1,1.5):
            with self.assertRaises(ValueError): self.game(starting_player_extra_cards=value)
            with self.assertRaises(ValueError): validate_settings(dict(values,starting_player_extra_cards=value))

    def test_cli_bonus_is_headless_and_validated(self):
        args=['--players','3','--hand','1','--starting-player','2','--starting-player-extra-cards','2']
        with patch('portable_deck.cli.run_cli',return_value=0) as run: main(args)
        self.assertEqual([len(p.hand) for p in run.call_args.args[0].players],[1,3,1])
        with patch('sys.stderr',new_callable=io.StringIO):
            with self.assertRaises(SystemExit): main(['--starting-player-extra-cards','-1'])
        script=f"import sys;from portable_deck.cli import main;main({args+['--json']!r});assert 'tkinter' not in sys.modules"
        result=subprocess.run([sys.executable,'-B','-c',script],input='quit\n',capture_output=True,text=True,
                              timeout=30,cwd=Path(__file__).resolve().parents[2])
        self.assertEqual(result.returncode,0,result.stderr)
