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
from portable_deck.core.initialtable import populate_initial_table
from portable_deck.core.playerview import build_player_table_view
from portable_deck.core.rulesoverview import build_rules_overview, format_rules_overview
from portable_deck.core.settingsvalidation import validate_settings
from portable_deck.app.deckcheck import check_deck
from portable_deck.app.newgame import create_game
from portable_deck.app.sessionstorage import save_session, load_session
from portable_deck.app.settingspresets import save_preset, load_preset
from portable_deck.cli import main


class InitialTableSourcesTests(unittest.TestCase):
    def game(self, **options):
        defaults = dict(enable_draw_pile_setup=True,
                        draw_pile_setup=[dict(id='reserve', name='Reserve', owner=None, count=6),
                                         dict(id='extra', name='Extra', owner=None, count=4, mode='independent',
                                              definition={'types': ['Other'], 'cards': [[1, 2, 3, 4]]})],
                        enable_initial_table_cards=True, initial_table_card_count=5,
                        enable_initial_table_sources=True,
                        initial_table_sources=['extra', 'main', 'reserve', 'extra', 'reserve'], enable_undo=True)
        defaults.update(options)
        return Game(2, Deck.from_definition({'types': ['Main'], 'cards': [list(range(1, 17))]},
                                          path='embedded-test.json'), **defaults)

    def start(self, g, hand=1):
        with patch('portable_deck.core.drawpile.DrawPile.shuffle'):
            g.start(hand)

    def test_interleaved_sources_follow_card_order_and_conserve_all_sets(self):
        g = self.game()
        self.start(g)
        self.assertEqual([e['card'] for e in g.table_cards],
                         ['1 of Other', '9 of Main', '3 of Main', '2 of Other', '4 of Main'])
        self.assertEqual(g.draw_piles.get('extra').cards, ['3 of Other', '4 of Other'])
        self.assertEqual(g.draw_piles.get('reserve').cards, [f'{i} of Main' for i in range(5, 9)])
        cards = [c for p in g.players for c in p.hand] + [e['card'] for e in g.table_cards]
        cards += [card for pile in g.draw_piles.view() for card in g.draw_piles.get(pile.id).cards]
        self.assertEqual(Counter(cards), Counter(list(g.deck.definition.expanded_cards()) + [f'{i} of Other' for i in range(1, 5)]))
        self.assertEqual([e['position'] for e in g.table_cards], [[0, i] for i in range(5)])
        self.assertTrue(all(e['face_up'] for e in g.table_cards))

    def test_custom_layout_facing_and_sources_are_independent(self):
        layout = [dict(position=[i, 1], face_up=i % 2 == 0) for i in range(5)]
        g = self.game(enable_initial_table_layout=True, initial_table_layout=layout)
        self.start(g)
        self.assertEqual([e['position'] for e in g.table_cards], [[i, 1] for i in range(5)])
        self.assertEqual([e['face_up'] for e in g.table_cards], [True, False, True, False, True])
        for viewer in range(2):
            view = build_player_table_view(g, viewer)
            self.assertIsNone(view.cards[1].card)
            self.assertIsNone(view.cards[3].card)
        rules = format_rules_overview(build_rules_overview(g))
        self.assertIn('Initial table card sources', rules)
        self.assertIn('extra', rules)
        self.assertNotIn('of Other', rules)

    def test_combined_demand_includes_hands_personal_piles_and_discards(self):
        g = self.game(deal_starting_hands_from_piles=True, initial_hand_sources=['reserve', 'main'],
                      enable_personal_piles=True, enable_initial_personal_piles=True,
                      initial_personal_piles=[dict(owner=0, pile=0, count=2, source='reserve')],
                      enable_initial_discard_piles=True,
                      initial_discard_piles=[dict(pile=0, count=2, source='reserve')])
        # Reserve demand: hand 1 + personal 2 + table 2 + discard 2 > 6.
        before = copy.deepcopy(g.capture_undo_state())
        with patch.object(g.deck, 'shuffle') as shuffle:
            with self.assertRaises(ValueError): g.start(1)
        shuffle.assert_not_called()
        self.assertEqual(g.capture_undo_state(), before)
        g.initial_discard_piles[0]['count'] = 1
        self.start(g)
        self.assertEqual(len(g.discard_pile), 1)
        self.assertFalse(g.draw_piles.get('reserve').cards)

    def test_unknown_private_and_combined_short_sources_fail_before_mutation(self):
        for sources in [['missing'] * 5, ['private'] * 5, ['extra'] * 5]:
            g = self.game(initial_table_sources=sources)
            g.draw_pile_setup.append(dict(id='private', name='Private', owner=0, count=5))
            before = copy.deepcopy(g.capture_undo_state())
            with patch.object(g.deck, 'shuffle') as shuffle:
                with self.assertRaises(ValueError): g.start(0)
            shuffle.assert_not_called()
            self.assertEqual(g.capture_undo_state(), before)

    def test_populate_validates_all_source_capacity_before_consuming_any_card(self):
        g = self.game(initial_table_sources=['main', 'extra', 'main', 'extra', 'extra'])
        g.draw_piles.add('extra', 'Extra', ['Only 1', 'Only 2'])
        before = copy.deepcopy(g.capture_undo_state())
        with self.assertRaises(ValueError): populate_initial_table(g)
        self.assertEqual(g.capture_undo_state(), before)

    def test_disabled_feature_and_parent_preserve_single_source_behavior(self):
        sources = ['missing'] * 5
        g = self.game(enable_initial_table_sources=False, initial_table_sources=sources)
        sources[0] = 'changed'
        self.assertEqual(g.initial_table_sources[0], 'missing')
        self.start(g)
        self.assertTrue(all(e['card'].endswith('of Main') for e in g.table_cards))
        for disabled in [dict(enable_initial_table_cards=False), dict(enable_table=False)]:
            g = self.game(initial_table_sources=['missing'] * 5, **disabled)
            self.start(g)
            self.assertFalse(g.table_cards)

    def test_invalid_source_shapes_flags_ids_and_count(self):
        for sources in [None, {}, [], ['main'], [''] * 5, [True] * 5, [' main'] * 5, ['main '] * 5]:
            with self.subTest(sources=sources):
                with self.assertRaises(ValueError): self.game(initial_table_sources=sources)
        with self.assertRaises(ValueError): self.game(enable_initial_table_sources=1)

    def test_save_undo_restart_new_deal_and_legacy_defaults(self):
        g = self.game(allow_take_from_table=True, enable_special_actions=True, allow_new_deal=True)
        self.start(g)
        original = copy.deepcopy(g.table_cards)
        g.session.execute('take_table_card', card_index=0)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'save.json'; save_session(g, path)
            loaded = load_session(Game, path)
            self.assertEqual(loaded.initial_table_sources, g.initial_table_sources)
            self.assertTrue(loaded.enable_initial_table_sources)
            self.assertTrue(loaded.session.undo())
            self.assertEqual(loaded.table_cards, original)
            for new_game in [loaded.restart(), loaded]:
                if new_game is loaded:
                    self.assertTrue(new_game.session.execute('new_deal').success)
                self.assertEqual([e['card'].endswith('of Other') for e in new_game.table_cards],
                                 [True, False, False, True, False])
            data = json.loads(path.read_text(encoding='utf-8'))
            del data['enable_initial_table_sources']; del data['initial_table_sources']
            path.write_text(json.dumps(data), encoding='utf-8')
            legacy = load_session(Game, path)
            self.assertFalse(legacy.enable_initial_table_sources)
            self.assertEqual(legacy.table_cards, g.table_cards)

    def test_presets_deck_check_and_invalid_saves_share_source_validation(self):
        g = self.game()
        values = dict(num_players=2, cards_per_player=1, enable_draw_pile_setup=True,
                      draw_pile_setup=g.draw_pile_setup, enable_initial_table_cards=True,
                      initial_table_card_count=5, enable_initial_table_sources=True,
                      initial_table_sources=g.initial_table_sources)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'preset.json'
            settings = load_preset(path, save_preset(path, values)).settings
            self.assertTrue(settings['enable_initial_table_sources'])
            self.assertEqual(check_deck(settings['deck_path'], 2, 1, settings).required, 13)
            self.assertEqual(len(create_game(settings).table_cards), 5)
            for sources in [['missing'] * 5, ['extra'] * 5]:
                with self.assertRaises(ValueError): validate_settings(dict(values, initial_table_sources=sources))
            self.start(g)
            path = Path(folder) / 'save.json'; save_session(g, path)
            original = json.loads(path.read_text(encoding='utf-8'))
            for sources in [[], ['missing'] * 5, [''] * 5, [False] * 5]:
                data = copy.deepcopy(original); data['initial_table_sources'] = sources
                path.write_text(json.dumps(data), encoding='utf-8')
                with self.assertRaises(ValueError): load_session(Game, path)

    def test_cli_sources_work_with_automatic_or_explicit_slots_and_stay_headless(self):
        args = ['--players', '2', '--hand', '0', '--independent-draw-pile']
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'extra.json'
            path.write_text(json.dumps({'types': ['Other'], 'cards': [[1, 2, 3]]}), encoding='utf-8')
            args += ['extra', 'Extra', 'shared', str(path), '--initial-table-source', 'extra',
                     '--initial-table-source', 'main', '--initial-table-source', 'extra', '--json']
            with patch('portable_deck.cli.run_cli', return_value=0) as run: main(args)
            g = run.call_args.args[0]
            self.assertEqual(g.initial_table_card_count, 3)
            self.assertEqual([e['card'].endswith('of Other') for e in g.table_cards], [True, False, True])
            explicit = args + ['--initial-table-slot', '1', '1', 'down', '--initial-table-slot', '2', '1', 'up',
                               '--initial-table-slot', '2', '2', 'down']
            with patch('portable_deck.cli.run_cli', return_value=0) as run: main(explicit)
            self.assertEqual([e['face_up'] for e in run.call_args.args[0].table_cards], [False, True, False])
            script = f"import sys;from portable_deck.cli import main;main({explicit!r});assert 'tkinter' not in sys.modules"
            result = subprocess.run([sys.executable, '-B', '-c', script], input='show\nquit\n', text=True,
                                    capture_output=True, timeout=30, cwd=Path(__file__).resolve().parents[1])
            self.assertEqual(result.returncode, 0, result.stderr)
            view = next(json.loads(line)['view'] for line in result.stdout.splitlines() if json.loads(line)['type'] == 'view')
            self.assertIsNone(view['table']['cards'][0]['card'])
            self.assertIsNone(view['table']['cards'][2]['card'])
            for bad in [args + ['--initial-table-cards', '4', 'main'],
                        args + ['--initial-table-slot', '1', '1', 'up'],
                        ['--initial-table-source', 'missing']]:
                with patch('sys.stderr', new_callable=io.StringIO):
                    with self.assertRaises(SystemExit): main(bad)
