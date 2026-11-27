import copy
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from portable_deck.core.deck import Deck
from portable_deck.core.game import Game
from portable_deck.core.gamesession import export_session, restore_session
from portable_deck.app.newgame import create_game
from portable_deck.app.deckcheck import check_deck
from portable_deck.app.sessionstorage import save_session, load_session
from portable_deck.app.settingspresets import save_preset, load_preset
from portable_deck.cli import main


class InitialPersonalPileTests(unittest.TestCase):
    def game(self, **kwargs):
        deck = Deck.from_definition({'types': ['Test'], 'cards': [list(range(1, 13))]})
        defaults = dict(enable_personal_piles=True, personal_pile_count=2, enable_undo=True,
                        enable_initial_personal_piles=True,
                        initial_personal_piles=[dict(owner=0, pile=0, count=3, source='main'),
                                                dict(owner=1, pile=1, count=2, source='main')])
        defaults.update(kwargs)
        return Game(2, deck, **defaults)

    def test_hands_then_personal_piles_preserve_all_cards(self):
        game = self.game()
        with patch.object(game.deck, 'shuffle'):
            game.start(1)
        self.assertEqual([p.hand for p in game.players], [['1 of Test'], ['2 of Test']])
        self.assertEqual(game.personal_piles, [[['3 of Test','4 of Test','5 of Test'], []],
                                              [[], ['6 of Test','7 of Test']]])
        self.assertEqual(game.deck.flat_deck, [f'{i} of Test' for i in range(8,13)])

    def test_split_and_independent_sources_share_capacity_with_hands(self):
        game = self.game(enable_draw_pile_setup=True,
                         draw_pile_setup=[dict(id='split',name='Split',owner=0,count=4),
                             dict(id='own',name='Own',owner=1,count=5,mode='independent',
                                  definition={'types':['Own'],'cards':[[1,2,3,4,5]]})],
                         deal_starting_hands_from_piles=True,initial_hand_sources=['split','own'],
                         initial_personal_piles=[dict(owner=0,pile=0,count=3,source='split'),
                                                 dict(owner=1,pile=0,count=4,source='own')])
        game.start(1)
        self.assertEqual([len(p.hand) for p in game.players],[1,1])
        self.assertEqual([len(p[0]) for p in game.personal_piles],[3,4])
        self.assertFalse(game.draw_piles.get('split').cards)
        self.assertFalse(game.draw_piles.get('own').cards)
        self.assertEqual(len(game.deck.flat_deck),8)

    def test_insufficient_combined_capacity_fails_before_mutation(self):
        for source in ('main','shared'):
            game = self.game(enable_draw_pile_setup=True,
                draw_pile_setup=[dict(id='shared',name='Shared',owner=None,count=4)],
                initial_personal_piles=[dict(owner=0,pile=0,count=3,source=source),
                                        dict(owner=1,pile=0,count=3,source=source)])
            before = copy.deepcopy(game.capture_undo_state())
            with patch.object(game.deck,'shuffle') as shuffle:
                with self.assertRaises(ValueError): game.start(2)
            shuffle.assert_not_called()
            self.assertEqual(game.capture_undo_state(),before)

    def test_personal_pile_ordering_is_applied(self):
        rules = [[dict(ordered=True,order_by='time',new_card='bottom'),
                  dict(ordered=True,order_by='size',size_order='down')]]
        game=self.game(personal_pile_settings=rules,initial_personal_piles=[
            dict(owner=0,pile=0,count=3,source='main'),dict(owner=0,pile=1,count=3,source='main')])
        with patch.object(game.deck,'shuffle'): game.start(0)
        self.assertEqual(game.personal_piles[0][0],['3 of Test','2 of Test','1 of Test'])
        self.assertEqual(game.personal_piles[0][1],['6 of Test','5 of Test','4 of Test'])

    def test_unequal_piles_are_filled_in_player_pile_order(self):
        game = self.game(unequal_personal_piles=True, personal_pile_counts=[0,2],
                         initial_personal_piles=[dict(owner=1,pile=1,count=2,source='main'),
                                                 dict(owner=1,pile=0,count=1,source='main')])
        with patch.object(game.deck,'shuffle'): game.start(0)
        self.assertEqual(game.personal_piles,[[],[['1 of Test'],['2 of Test','3 of Test']]])

    def test_feature_and_parent_switches_leave_piles_empty(self):
        for settings in (dict(enable_initial_personal_piles=False),dict(enable_personal_piles=False),dict(enable_table=False),
                         dict(initial_personal_piles=[dict(owner=0,pile=0,count=0,source='missing')])):
            game=self.game(**settings)
            game.start(6)
            self.assertFalse(any(pile for group in game.personal_piles for pile in group))

    def test_invalid_entries_and_owner_access_are_rejected(self):
        entry=dict(owner=0,pile=0,count=1,source='main')
        for change in (dict(owner=True),dict(owner=2),dict(pile=2),dict(count=True),dict(count=-1),dict(source='')):
            with self.assertRaises(ValueError): self.game(initial_personal_piles=[entry|change])
        with self.assertRaises(ValueError): self.game(initial_personal_piles=[entry,entry])
        with self.assertRaises(ValueError): self.game(enable_initial_personal_piles=1)
        for source in ('missing','other'):
            game=self.game(enable_draw_pile_setup=True,draw_pile_setup=[dict(id='other',name='Other',owner=1,count=3)],
                           initial_personal_piles=[entry|dict(source=source)])
            with self.assertRaises(ValueError): game.start(0)

    def test_disk_save_undo_restart_and_legacy_defaults(self):
        game=self.game()
        game.start(1)
        original=copy.deepcopy(game.personal_piles)
        game.session.execute('draw_card')
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'save.json'
            save_session(game,path)
            loaded=load_session(Game,path)
        self.assertEqual(loaded.personal_piles,original)
        self.assertTrue(loaded.session.undo())
        self.assertEqual(loaded.personal_piles,original)
        restarted=loaded.restart()
        self.assertEqual([list(map(len,group)) for group in restarted.personal_piles],[[3,0],[0,2]])
        self.assertEqual(len(restarted.deck.flat_deck),5)
        state=export_session(game)
        del state['enable_initial_personal_piles']; del state['initial_personal_piles']
        legacy=restore_session(Game,state)
        self.assertFalse(legacy.enable_initial_personal_piles)
        self.assertEqual(legacy.personal_piles,original)

    def test_preset_check_and_new_game_agree(self):
        values=dict(num_players=2,cards_per_player=1,enable_personal_piles=True,personal_pile_count=2,
                    enable_initial_personal_piles=True,initial_personal_piles=[dict(owner=0,pile=1,count=3,source='main')])
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'preset.json'
            saved=save_preset(path,values)
            settings=load_preset(path,saved).settings
            with patch('portable_deck.core.drawpile.DrawPile.shuffle',side_effect=AssertionError('Check shuffled')):
                capacity=check_deck(settings['deck_path'],2,1,settings)
            self.assertEqual(capacity.required,5)
            game=create_game(settings)
        self.assertEqual(len(game.personal_piles[0][1]),3)

    def test_cli_configures_starting_piles_without_affecting_hands(self):
        with patch('portable_deck.cli.run_cli',return_value=0) as run:
            main(['--players','2','--hand','1','--initial-personal-pile','1','2','3','main'])
        game=run.call_args.args[0]
        self.assertTrue(game.enable_initial_personal_piles)
        self.assertEqual([len(p.hand) for p in game.players],[1,1])
        self.assertEqual(len(game.personal_piles[0][1]),3)
        with patch('sys.stderr',new_callable=io.StringIO):
            with self.assertRaises(SystemExit):
                main(['--players','2','--initial-personal-pile','1','1','999','main'])
