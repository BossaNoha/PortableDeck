import copy
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from portable_deck.core.deck import Deck
from portable_deck.core.game import Game
from portable_deck.core.gamesession import export_session, restore_session
from portable_deck.core.playerview import build_player_table_view
from portable_deck.app.deckcheck import check_deck
from portable_deck.app.newgame import create_game
from portable_deck.app.sessionstorage import save_session, load_session
from portable_deck.app.settingspresets import save_preset, load_preset
from portable_deck.cli import main


class InitialTableTests(unittest.TestCase):
    def game(self, **kwargs):
        defaults=dict(enable_initial_table_cards=True,initial_table_card_count=3,enable_undo=True)
        defaults.update(kwargs)
        return Game(2,Deck.from_definition({'types':['Test'],'cards':[list(range(1,13))]}),**defaults)

    def test_initial_table_follows_hands_and_personal_piles(self):
        game=self.game(enable_personal_piles=True,enable_initial_personal_piles=True,
                       initial_personal_piles=[dict(owner=0,pile=0,count=2,source='main')])
        with patch.object(game.deck,'shuffle'): game.start(1)
        self.assertEqual([p.hand for p in game.players],[['1 of Test'],['2 of Test']])
        self.assertEqual(game.personal_piles[0][0],['3 of Test','4 of Test'])
        self.assertEqual([c['card'] for c in game.table_cards],['5 of Test','6 of Test','7 of Test'])
        self.assertEqual([c['position'] for c in game.table_cards],[[0,0],[0,1],[0,2]])
        self.assertTrue(all(c['face_up'] and c['player']=='Setup' for c in game.table_cards))
        self.assertEqual(len(game.deck.flat_deck),5)
        for viewer in range(2):
            self.assertEqual(len(build_player_table_view(game,viewer).cards),3)

    def test_shared_independent_source_and_combined_demand(self):
        setup=[dict(id='set',name='Set',owner=None,count=5,mode='independent',
                    definition={'types':['Other'],'cards':[[1,2,3,4,5]]})]
        game=self.game(enable_draw_pile_setup=True,draw_pile_setup=setup,
                       deal_starting_hands_from_piles=True,initial_hand_sources=['set','set'],
                       initial_table_source='set')
        game.start(1)
        self.assertEqual(len(game.deck.flat_deck),12)
        self.assertEqual(len(game.table_cards),3)
        self.assertFalse(game.draw_piles.get('set').cards)
        too_many=self.game(enable_draw_pile_setup=True,draw_pile_setup=setup,
                          deal_starting_hands_from_piles=True,initial_hand_sources=['set','set'],
                          initial_table_source='set',initial_table_card_count=4)
        with patch.object(too_many.deck,'shuffle') as shuffle:
            with self.assertRaises(ValueError): too_many.start(1)
        shuffle.assert_not_called()

    def test_space_and_card_shortages_fail_before_any_mutation(self):
        for settings in (dict(initial_table_card_count=11),
                         dict(enable_table_limits=True,max_table_rows=1,max_table_columns=2)):
            game=self.game(**settings)
            before=copy.deepcopy(game.capture_undo_state())
            with patch.object(game.deck,'shuffle') as shuffle:
                with self.assertRaises(ValueError): game.start(1)
            shuffle.assert_not_called()
            self.assertEqual(game.capture_undo_state(),before)

    def test_automatic_positions_respect_limits_and_player_rows(self):
        for settings in (dict(enable_table_limits=True,max_table_rows=2,max_table_columns=2),
                         dict(allow_play_in_front_of_players=True)):
            game=self.game(**settings)
            game.start(0)
            positions=[tuple(c['position']) for c in game.table_cards]
            self.assertEqual(len(set(positions)),3)
            self.assertTrue(all(game.within_table_limits(p) for p in positions))
        game=self.game(allow_play_in_front_of_players=True,enable_table_limits=True,
                       max_table_columns=2,max_table_rows=2)
        with self.assertRaises(ValueError): game.start(0)

    def test_disabled_and_zero_count_setup_is_inactive(self):
        for settings in (dict(enable_initial_table_cards=False),dict(enable_table=False),dict(initial_table_card_count=0)):
            game=self.game(initial_table_source='missing',**settings)
            game.start(6)
            self.assertEqual(game.table_cards,[])

    def test_invalid_config_and_nonshared_source_rejected(self):
        for settings in (dict(enable_initial_table_cards=1),dict(initial_table_card_count=True),
                         dict(initial_table_card_count=-1),dict(initial_table_source='')):
            with self.assertRaises(ValueError): self.game(**settings)
        for source in ('private','missing'):
            game=self.game(enable_draw_pile_setup=True,
                           draw_pile_setup=[dict(id='private',name='Private',owner=0,count=3)],
                           initial_table_source=source)
            with patch.object(game.deck,'shuffle') as shuffle:
                with self.assertRaises(ValueError): game.start(0)
            shuffle.assert_not_called()

    def test_live_save_undo_restart_and_legacy_defaults(self):
        game=self.game(allow_take_from_table=True)
        game.start(1)
        original=copy.deepcopy(game.table_cards)
        self.assertTrue(game.session.execute('take_table_card',card_index=0).success)
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'save.json'
            save_session(game,path)
            loaded=load_session(Game,path)
        self.assertEqual(loaded.table_cards,game.table_cards)
        self.assertTrue(loaded.session.undo())
        self.assertEqual(loaded.table_cards,original)
        restarted=loaded.restart()
        self.assertEqual(len(restarted.table_cards),3)
        self.assertEqual(len(restarted.deck.flat_deck),7)
        state=export_session(game)
        for key in ('enable_initial_table_cards','initial_table_card_count','initial_table_source'): del state[key]
        legacy=restore_session(Game,state)
        self.assertFalse(legacy.enable_initial_table_cards)
        self.assertEqual(legacy.table_cards,game.table_cards)

    def test_preset_and_check_share_capacity_and_geometry_rules(self):
        values=dict(num_players=2,cards_per_player=1,enable_initial_table_cards=True,initial_table_card_count=3,
                    enable_table_limits=True,max_table_rows=1,max_table_columns=3)
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'preset.json'
            saved=save_preset(path,values)
            settings=load_preset(path,saved).settings
        with patch('portable_deck.core.drawpile.DrawPile.shuffle',side_effect=AssertionError('Check shuffled')):
            result=check_deck(settings['deck_path'],2,1,settings)
        self.assertEqual(result.required,5)
        self.assertEqual(len(create_game(settings).table_cards),3)
        settings['initial_table_card_count']=4
        with self.assertRaises(ValueError): check_deck(settings['deck_path'],2,1,settings)
        with self.assertRaises(ValueError): create_game(settings)

    def test_cli_configures_table_and_remains_headless(self):
        with patch('portable_deck.cli.run_cli',return_value=0) as run:
            main(['--players','2','--hand','1','--initial-table-cards','3','main'])
        self.assertEqual(len(run.call_args.args[0].table_cards),3)
        script=("import sys;from portable_deck.cli import main;"
                "main(['--players','2','--hand','0','--initial-table-cards','2','main','--json']);"
                "assert 'tkinter' not in sys.modules")
        result=subprocess.run([sys.executable,'-B','-c',script],input='quit\n',capture_output=True,text=True,
                              timeout=30,cwd=Path(__file__).resolve().parents[2])
        self.assertEqual(result.returncode,0,result.stderr)
        with patch('sys.stderr',new_callable=io.StringIO):
            with self.assertRaises(SystemExit): main(['--initial-table-cards','-1','main'])
