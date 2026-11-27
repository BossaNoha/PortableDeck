import copy
import io
import json
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from unittest.mock import patch

from portable_deck.core.deck import Deck
from portable_deck.core.game import Game
from portable_deck.core.gamesession import export_session, restore_session
from portable_deck.app.deckcheck import check_deck
from portable_deck.app.newgame import create_game
from portable_deck.app.sessionstorage import save_session,load_session
from portable_deck.app.settingspresets import save_preset,load_preset
from portable_deck.cli import main


class InitialDiscardTests(unittest.TestCase):
    def game(self, **kwargs):
        settings=dict(enable_initial_discard_piles=True,shared_discard_pile_count=2,enable_undo=True,
                      initial_discard_piles=[dict(pile=1,count=2,source='main'),dict(pile=0,count=2,source='main')])
        settings.update(kwargs)
        return Game(2,Deck.from_definition({'types':['Test'],'cards':[list(range(1,13))]}),**settings)

    def test_discard_setup_runs_last_and_last_card_is_top(self):
        game=self.game(enable_personal_piles=True,enable_initial_personal_piles=True,
                       initial_personal_piles=[dict(owner=0,pile=0,count=2,source='main')],
                       enable_initial_table_cards=True,initial_table_card_count=2)
        with patch.object(game.deck,'shuffle'): game.start(1)
        self.assertEqual([p.hand for p in game.players],[['1 of Test'],['2 of Test']])
        self.assertEqual(game.personal_piles[0][0],['3 of Test','4 of Test'])
        self.assertEqual([c['card'] for c in game.table_cards],['5 of Test','6 of Test'])
        self.assertEqual(game.discard_piles,[['7 of Test','8 of Test'],['9 of Test','10 of Test']])
        all_cards=game.deck.flat_deck+[c for p in game.players for c in p.hand]
        all_cards += [c for group in game.personal_piles for pile in group for c in pile]
        all_cards += [entry['card'] for entry in game.table_cards]+[c for pile in game.discard_piles for c in pile]
        self.assertEqual(Counter(all_cards),Counter(game.deck.definition.expanded_cards()))

    def test_independent_shared_source_covers_all_initial_destinations(self):
        game=self.game(enable_draw_pile_setup=True,draw_pile_setup=[dict(id='shared',name='Shared',owner=None,
                           count=6,mode='independent',definition={'types':['Separate'],'cards':[list(range(6))]})],
                       deal_starting_hands_from_piles=True,initial_hand_sources=['shared','shared'],
                       enable_personal_piles=True,enable_initial_personal_piles=True,
                       initial_personal_piles=[dict(owner=0,pile=0,count=1,source='shared')],
                       enable_initial_table_cards=True,initial_table_card_count=1,initial_table_source='shared',
                       initial_discard_piles=[dict(pile=0,count=2,source='shared')])
        game.start(1)
        self.assertFalse(game.draw_piles.get('shared').cards)
        self.assertEqual(len(game.deck.flat_deck),12)
        self.assertEqual(len(game.discard_piles[0]),2)

    def test_shared_or_main_shortage_fails_before_shuffle_and_deal(self):
        for source in ('main','shared'):
            game=self.game(enable_draw_pile_setup=True,
                           draw_pile_setup=[dict(id='shared',name='Shared',owner=None,count=3)],
                           initial_discard_piles=[dict(pile=0,count=4,source=source),dict(pile=1,count=4,source=source)])
            before=copy.deepcopy(game.capture_undo_state())
            with patch.object(game.deck,'shuffle') as shuffle:
                with self.assertRaises(ValueError): game.start(1)
            shuffle.assert_not_called()
            self.assertEqual(game.capture_undo_state(),before)

    def test_switches_zero_and_disabled_table(self):
        for settings in (dict(enable_initial_discard_piles=False),dict(enable_discard_pile=False),
                         dict(initial_discard_piles=[dict(pile=0,count=0,source='missing')])):
            game=self.game(**settings)
            game.start(6)
            self.assertEqual(game.discard_piles,[[],[]])
        game=self.game(enable_table=False)
        game.start(0)
        self.assertEqual([len(p) for p in game.discard_piles],[2,2])

    def test_invalid_entries_and_private_sources_are_rejected(self):
        entry=dict(pile=0,count=1,source='main')
        for changes in (dict(pile=True),dict(pile=2),dict(count=True),dict(count=-1),dict(source='')):
            with self.assertRaises(ValueError): self.game(initial_discard_piles=[entry|changes])
        with self.assertRaises(ValueError): self.game(initial_discard_piles=[entry,entry])
        with self.assertRaises(ValueError): self.game(enable_initial_discard_piles=1)
        for source in ('missing','private'):
            game=self.game(enable_draw_pile_setup=True,draw_pile_setup=[dict(id='private',name='Private',owner=0,count=3)],
                           initial_discard_piles=[entry|dict(source=source)])
            with self.assertRaises(ValueError): game.start(0)

    def test_saved_live_contents_undo_restart_and_legacy_defaults(self):
        game=self.game(allow_draw_from_discard=True)
        with patch.object(game.deck,'shuffle'): game.start(1)
        before=copy.deepcopy(game.discard_piles)
        result=game.session.execute('draw_from_discard',pile_index=1)
        self.assertTrue(result.success)
        self.assertEqual(game.players[0].hand[-1],before[1][-1])
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'game.json';save_session(game,path);loaded=load_session(Game,path)
        self.assertEqual(loaded.discard_piles,game.discard_piles)
        self.assertTrue(loaded.session.undo())
        self.assertEqual(loaded.discard_piles,before)
        restarted=loaded.restart()
        self.assertEqual([len(p) for p in restarted.discard_piles],[2,2])
        self.assertEqual(len(restarted.deck.flat_deck),6)
        state=export_session(game)
        del state['enable_initial_discard_piles'];del state['initial_discard_piles']
        legacy=restore_session(Game,state)
        self.assertFalse(legacy.enable_initial_discard_piles)
        self.assertEqual(legacy.discard_piles,game.discard_piles)

    def test_preset_capacity_check_and_game_creation_agree(self):
        settings=dict(num_players=2,cards_per_player=1,shared_discard_pile_count=2,
                      enable_initial_discard_piles=True,initial_discard_piles=[dict(pile=1,count=3,source='main')])
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'preset.json';saved=save_preset(path,settings);settings=load_preset(path,saved).settings
        with patch('portable_deck.core.drawpile.DrawPile.shuffle',side_effect=AssertionError('Check shuffled')):
            capacity=check_deck(settings['deck_path'],2,1,settings)
        self.assertEqual(capacity.required,5)
        self.assertEqual(len(create_game(settings).discard_piles[1]),3)
        settings['initial_discard_piles'][0]['count']=100
        self.assertFalse(check_deck(settings['deck_path'],2,1,settings).sufficient)
        with self.assertRaises(ValueError): create_game(settings)

    def test_cli_configures_multiple_piles_and_rejects_bad_target(self):
        with patch('portable_deck.cli.run_cli',return_value=0) as run:
            main(['--players','2','--hand','1','--shared-discards','2',
                  '--initial-discard-pile','1','1','main','--initial-discard-pile','2','3','main'])
        game=run.call_args.args[0]
        self.assertEqual([len(p) for p in game.discard_piles],[1,3])
        with patch('sys.stderr',new_callable=io.StringIO):
            with self.assertRaises(SystemExit): main(['--initial-discard-pile','2','1','main'])

    def test_cli_stays_headless(self):
        script=("import sys;from portable_deck.cli import main;"
                "main(['--players','2','--hand','0','--initial-discard-pile','1','1','main','--json']);"
                "assert 'tkinter' not in sys.modules")
        result=subprocess.run([sys.executable,'-B','-c',script],input='quit\n',capture_output=True,text=True,
                              timeout=30,cwd=Path(__file__).resolve().parents[1])
        self.assertEqual(result.returncode,0,result.stderr)
