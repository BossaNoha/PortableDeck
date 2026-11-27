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
from portable_deck.core.gamesession import export_session,restore_session
from portable_deck.core.rulesoverview import build_rules_overview,format_rules_overview
from portable_deck.core.settingsvalidation import validate_settings,recover_settings
from portable_deck.app.deckcheck import check_deck
from portable_deck.app.newgame import create_game
from portable_deck.app.sessionstorage import save_session,load_session
from portable_deck.app.settingspresets import save_preset,load_preset
from portable_deck.cli import main


class IndividualInitialHandTests(unittest.TestCase):
    def game(self, counts=None, **kwargs):
        return Game(3,Deck.from_definition({'types':['Test'],'cards':[list(range(1,13))]},path='embedded.json'),
                    enable_individual_initial_hands=kwargs.pop('enable_individual_initial_hands',True),
                    initial_hand_counts=[1,3,0] if counts is None else counts,enable_undo=True,**kwargs)

    def test_round_robin_skips_players_who_received_their_count(self):
        game=self.game()
        with patch.object(game.deck,'shuffle'): game.start(5)
        self.assertEqual([p.hand for p in game.players],[['1 of Test'],['2 of Test','3 of Test','4 of Test'],[]])
        self.assertEqual(len(game.deck.flat_deck),8)
        self.assertEqual(game.cards_per_player,5)

    def test_disabled_mode_and_all_zero_counts(self):
        game=self.game(enable_individual_initial_hands=False)
        game.start(2)
        self.assertEqual([len(p.hand) for p in game.players],[2,2,2])
        game=self.game([0,0,0]);game.start(50)
        self.assertEqual(len(game.deck.flat_deck),12)
        self.assertTrue(all(not p.hand for p in game.players))

    def test_shared_sources_and_other_initial_destinations_share_budget(self):
        game=self.game([2,1,0],enable_draw_pile_setup=True,
            draw_pile_setup=[dict(id='shared',name='Shared',owner=None,count=5)],
            deal_starting_hands_from_piles=True,initial_hand_sources=['shared','shared','main'],
            enable_initial_table_cards=True,initial_table_card_count=1,initial_table_source='shared',
            enable_initial_discard_piles=True,initial_discard_piles=[dict(pile=0,count=1,source='shared')])
        game.start(0)
        self.assertEqual([len(p.hand) for p in game.players],[2,1,0])
        self.assertFalse(game.draw_piles.get('shared').cards)
        self.assertEqual(len(game.table_cards),1)
        self.assertEqual(len(game.discard_pile),1)
        self.assertEqual(len(game.deck.flat_deck),7)

    def test_owned_draw_piles_supply_each_players_individual_size(self):
        game=self.game([2,3,1],enable_draw_pile_setup=True,
                       draw_pile_setup=[dict(id='p1',name='P1',owner=0,count=2),
                                        dict(id='p2',name='P2',owner=1,count=3)],
                       deal_starting_hands_from_piles=True,initial_hand_sources=['p1','p2','main'])
        game.start(0)
        self.assertEqual([len(p.hand) for p in game.players],[2,3,1])
        self.assertFalse(game.draw_piles.get('p1').cards)
        self.assertFalse(game.draw_piles.get('p2').cards)
        self.assertEqual(len(game.deck.flat_deck),6)

    def test_main_and_shared_shortages_fail_before_mutation(self):
        for settings in ({},dict(enable_draw_pile_setup=True,
                draw_pile_setup=[dict(id='shared',name='Shared',owner=None,count=5)],
                deal_starting_hands_from_piles=True,initial_hand_sources=['shared']*3)):
            game=self.game([5,5,5],**settings)
            before=copy.deepcopy(game.capture_undo_state())
            with patch.object(game.deck,'shuffle') as shuffle:
                with self.assertRaises(ValueError): game.start(0)
            shuffle.assert_not_called()
            self.assertEqual(game.capture_undo_state(),before)

    def test_invalid_counts_are_rejected_and_input_is_copied(self):
        for counts in ([1,2],[-1,2,3],[True,2,3],[1.0,2,3],'123'):
            with self.assertRaises(ValueError): self.game(counts)
        with self.assertRaises(ValueError): self.game(enable_individual_initial_hands=1)
        counts=[1,2,3];game=self.game(counts);counts[0]=99
        self.assertEqual(game.initial_hand_counts,[1,2,3])

    def test_save_undo_restart_and_legacy_defaults(self):
        game=self.game();game.start(5)
        game.session.execute('draw_card')
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'save.json';save_session(game,path);loaded=load_session(Game,path)
        self.assertEqual([len(p.hand) for p in loaded.players],[2,3,0])
        self.assertTrue(loaded.session.undo())
        self.assertEqual([len(p.hand) for p in loaded.players],[1,3,0])
        self.assertEqual([len(p.hand) for p in loaded.restart().players],[1,3,0])
        state=export_session(game)
        del state['enable_individual_initial_hands'];del state['initial_hand_counts']
        legacy=restore_session(Game,state)
        self.assertFalse(legacy.enable_individual_initial_hands)
        self.assertEqual([len(p.hand) for p in legacy.players],[2,3,0])

    def test_presets_capacity_check_and_validation_ignore_disabled_common_count(self):
        values=dict(num_players=3,cards_per_player=100,enable_individual_initial_hands=True,initial_hand_counts=[1,3,0])
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'preset.json';saved=save_preset(path,values);settings=load_preset(path,saved).settings
        with patch('portable_deck.core.drawpile.DrawPile.shuffle',side_effect=AssertionError('Check shuffled')):
            result=check_deck(settings['deck_path'],3,100,settings)
        self.assertEqual(result.required,4)
        self.assertEqual([len(p.hand) for p in create_game(settings).players],[1,3,0])
        bad=dict(values,initial_hand_counts=[1])
        with self.assertRaises(ValueError): validate_settings(bad)
        recovered,_=recover_settings(bad)
        self.assertFalse(recovered['enable_individual_initial_hands'])

    def test_rules_overview_displays_individual_counts(self):
        game=self.game();game.start(0)
        text=format_rules_overview(build_rules_overview(game))
        for player,count in zip(game.players,[1,3,0]): self.assertIn(f'{player.name}: {count}',text)
        self.assertNotIn('0 cards per player',text)

    def test_cli_supports_individual_counts_and_stays_headless(self):
        args=['--players','3','--hand','100','--initial-hand-count','1','--initial-hand-count','3','--initial-hand-count','0']
        with patch('portable_deck.cli.run_cli',return_value=0) as run: main(args)
        self.assertEqual([len(p.hand) for p in run.call_args.args[0].players],[1,3,0])
        with patch('sys.stderr',new_callable=io.StringIO):
            with self.assertRaises(SystemExit): main(['--players','3','--initial-hand-count','1'])
        script=f"import sys;from portable_deck.cli import main;main({args+['--json']!r});assert 'tkinter' not in sys.modules"
        result=subprocess.run([sys.executable,'-B','-c',script],input='quit\n',capture_output=True,text=True,
                              timeout=30,cwd=Path(__file__).resolve().parents[1])
        self.assertEqual(result.returncode,0,result.stderr)
