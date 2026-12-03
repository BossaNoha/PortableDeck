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
from portable_deck.core.initialtable import parse_initial_table_layout
from portable_deck.core.playerview import build_player_table_view
from portable_deck.core.rulesoverview import build_rules_overview, format_rules_overview
from portable_deck.core.settingsvalidation import validate_settings
from portable_deck.app.deckcheck import check_deck
from portable_deck.app.newgame import create_game
from portable_deck.app.sessionstorage import save_session, load_session
from portable_deck.app.settingspresets import save_preset, load_preset
from portable_deck.cli import main


class InitialTableLayoutTests(unittest.TestCase):
    def layout(self):
        return [{'position': [1, 2], 'face_up': False},
                {'position': [0, 0], 'face_up': True},
                {'position': [2, 1], 'face_up': False}]

    def game(self, **options):
        defaults = dict(enable_initial_table_cards=True, initial_table_card_count=3,
                        enable_initial_table_layout=True, initial_table_layout=self.layout(), enable_undo=True)
        defaults.update(options)
        return Game(2, Deck.from_definition({'types': ['Private'], 'cards': [list(range(1, 17))]},
                                          path='embedded-test.json'), **defaults)

    def start(self, game, hand=1):
        with patch('portable_deck.core.drawpile.DrawPile.shuffle'):
            game.start(hand)

    def test_exact_positions_facing_draw_order_and_conservation(self):
        g = self.game()
        self.start(g)
        self.assertEqual([entry['position'] for entry in g.table_cards], [[1, 2], [0, 0], [2, 1]])
        self.assertEqual([entry['face_up'] for entry in g.table_cards], [False, True, False])
        self.assertEqual([entry['card'] for entry in g.table_cards], ['3 of Private', '4 of Private', '5 of Private'])
        cards = [c for p in g.players for c in p.hand] + g.deck.flat_deck + [e['card'] for e in g.table_cards]
        self.assertEqual(Counter(cards), Counter(g.deck.definition.expanded_cards()))
        for viewer in range(2):
            view = build_player_table_view(g, viewer)
            self.assertEqual([card.card for card in view.cards], [None, '4 of Private', None])
        self.assertNotIn('3 of Private', json.dumps([g.game_log, g.history]))
        rules = format_rules_overview(build_rules_overview(g))
        self.assertIn('Row 2, column 3; face down', rules)
        self.assertNotIn('3 of Private', rules)

    def test_input_is_copied_and_disabled_layout_keeps_automatic_face_up_setup(self):
        layout = self.layout()
        g = self.game(initial_table_layout=layout)
        layout[0]['position'][0] = 9
        layout[0]['face_up'] = True
        self.assertEqual(g.initial_table_layout, self.layout())
        g = self.game(enable_initial_table_layout=False)
        self.start(g, 0)
        self.assertEqual([e['position'] for e in g.table_cards], [[0, 0], [0, 1], [0, 2]])
        self.assertTrue(all(e['face_up'] for e in g.table_cards))
        for settings in [dict(enable_initial_table_cards=False), dict(enable_table=False)]:
            g = self.game(**settings)
            self.start(g, 8)
            self.assertFalse(g.table_cards)

    def test_bad_layout_shapes_types_duplicates_and_count_are_rejected(self):
        cases = [None, {}, [None], [{'position': [0, 0]}],
                 [{'position': [False, 0], 'face_up': True}],
                 [{'position': [0.0, 0], 'face_up': True}],
                 [{'position': [-1, 0], 'face_up': True}],
                 [{'position': [0, 0, 0], 'face_up': True}],
                 [{'position': [0, 0], 'face_up': 1}],
                 [{'position': [0, 0], 'face_up': True, 'card': 'forged'}],
                 [{'position': [0, 0], 'face_up': True}] * 3,
                 [{'position': [0, 0], 'face_up': True}]]
        for layout in cases:
            with self.subTest(layout=layout):
                with self.assertRaises(ValueError): self.game(initial_table_layout=layout)
        with self.assertRaises(ValueError): self.game(enable_initial_table_layout=1)

    def test_geometry_and_occupied_slots_fail_before_shuffle_or_any_dealing(self):
        for options in [dict(enable_table_limits=True, max_table_rows=2, max_table_columns=3),
                        dict(allow_play_in_front_of_players=True)]:
            g = self.game(**options)
            before = copy.deepcopy(g.capture_undo_state())
            with patch.object(g.deck, 'shuffle') as shuffle:
                with self.assertRaises(ValueError): g.start(1)
            shuffle.assert_not_called()
            self.assertEqual(g.capture_undo_state(), before)
        g = self.game()
        g.table_cards = [dict(player='Setup', card='Existing', face_up=True, position=[1, 2])]
        before = copy.deepcopy(g.capture_undo_state())
        with self.assertRaises(ValueError): self.start(g)
        self.assertEqual(g.capture_undo_state(), before)

    def test_independent_shared_source_and_player_rows_fit_exactly(self):
        g = self.game(enable_draw_pile_setup=True,
                      draw_pile_setup=[dict(id='set', name='Set', owner=None, count=3, mode='independent',
                                            definition={'types': ['Other'], 'cards': [[1, 2, 3]]})],
                      initial_table_source='set', allow_play_in_front_of_players=True,
                      initial_table_layout=parse_initial_table_layout('1 3 down\n2 1 up\n2 2 down'),
                      enable_table_limits=True, max_table_rows=2, max_table_columns=3)
        self.start(g)
        self.assertEqual([e['card'] for e in g.table_cards], ['1 of Other', '2 of Other', '3 of Other'])
        self.assertEqual([e['position'] for e in g.table_cards], [[0, 2], [1, 0], [1, 1]])
        self.assertFalse(g.draw_piles.get('set').cards)
        self.assertEqual(len(g.deck.flat_deck), 14)

    def test_move_swap_take_and_flip_respect_hidden_identities(self):
        g = self.game(allow_move_cards_on_table=True, allow_positioned_play=True, occupied_slot_action='swap',
                      allow_take_from_table=True, enable_flipping=True, allow_flip_table=True)
        self.start(g)
        hidden = g.table_cards[0]['card']
        target = next(iter(g.available_table_positions()))
        moved = g.session.execute('move_table_card', card_index=0, target_position=target)
        self.assertTrue(moved.success)
        self.assertNotIn(hidden, json.dumps([moved.events, moved.messages]))
        replacement = g.players[0].hand[0]
        swapped = g.session.execute('swap_table_card', card_index=0, table_index=0)
        self.assertTrue(swapped.success)
        self.assertFalse(g.table_cards[0]['face_up'])
        for name in [hidden, replacement]:
            self.assertNotIn(name, json.dumps([swapped.events, swapped.messages]))
        self.assertIsNone(build_player_table_view(g, 1).cards[0].card)
        self.assertTrue(g.session.undo())
        taken = g.session.execute('take_table_card', card_index=0)
        self.assertTrue(taken.success)
        self.assertNotIn(hidden, json.dumps([taken.events, taken.messages]))
        self.assertTrue(g.session.undo())
        flipped = g.session.execute('flip_table_card', card_index=0)
        self.assertTrue(flipped.success)
        self.assertEqual(build_player_table_view(g, 1).cards[0].card, hidden)

    def test_save_undo_restart_and_new_deal_preserve_layout(self):
        g = self.game(allow_take_from_table=True, enable_special_actions=True, allow_new_deal=True)
        self.start(g)
        original = copy.deepcopy(g.table_cards)
        g.session.execute('take_table_card', card_index=0)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'save.json'
            save_session(g, path)
            loaded = load_session(Game, path)
            self.assertTrue(loaded.enable_initial_table_layout)
            self.assertEqual(loaded.initial_table_layout, self.layout())
            self.assertTrue(loaded.session.undo())
            self.assertEqual(loaded.table_cards, original)
            for new_game in [loaded.restart(), loaded]:
                if new_game is loaded:
                    self.assertTrue(new_game.session.execute('new_deal').success)
                self.assertEqual([e['position'] for e in new_game.table_cards], [e['position'] for e in self.layout()])
                self.assertEqual([e['face_up'] for e in new_game.table_cards], [False, True, False])
            data = json.loads(path.read_text(encoding='utf-8'))
            del data['enable_initial_table_layout']; del data['initial_table_layout']
            path.write_text(json.dumps(data), encoding='utf-8')
            legacy = load_session(Game, path)
            self.assertFalse(legacy.enable_initial_table_layout)
            self.assertEqual(legacy.table_cards, g.table_cards)

    def test_presets_capacity_geometry_and_invalid_saves_use_same_validation(self):
        values = dict(num_players=2, cards_per_player=1, enable_initial_table_cards=True,
                      initial_table_card_count=3, enable_initial_table_layout=True, initial_table_layout=self.layout())
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'preset.json'
            saved = save_preset(path, values)
            settings = load_preset(path, saved).settings
            result = check_deck(settings['deck_path'], 2, 1, settings)
            self.assertEqual(result.required, 5)
            self.assertEqual(create_game(settings).initial_table_layout, self.layout())
            with self.assertRaises(ValueError):
                validate_settings(dict(values, enable_table_limits=True, max_table_rows=1))
            g = self.game(); self.start(g)
            path = Path(folder) / 'save.json'; save_session(g, path)
            data = json.loads(path.read_text(encoding='utf-8'))
            data['initial_table_layout'][0]['face_up'] = 'down'
            path.write_text(json.dumps(data), encoding='utf-8')
            with self.assertRaises(ValueError): load_session(Game, path)

    def test_shared_parser_has_clear_one_based_input_and_rejects_bad_rows(self):
        self.assertEqual(parse_initial_table_layout(' 2 3 DOWN \n\n1 1 up\n3 2 down'), self.layout())
        for text in ['0 1 up', '1 -1 down', '1 1 maybe', '1 1', 'true 1 up', '1.5 1 up']:
            with self.assertRaisesRegex(ValueError, 'Layout line 1'):
                parse_initial_table_layout(text)

    def test_cli_repeated_slots_optional_count_and_private_headless_view(self):
        args = ['--players', '2', '--hand', '0', '--initial-table-slot', '1', '2', 'down',
                '--initial-table-slot', '2', '1', 'up', '--json']
        with patch('portable_deck.cli.run_cli', return_value=0) as run: main(args)
        g = run.call_args.args[0]
        self.assertEqual(len(g.table_cards), 2)
        self.assertEqual([e['position'] for e in g.table_cards], [[0, 1], [1, 0]])
        self.assertEqual([e['face_up'] for e in g.table_cards], [False, True])
        script = f"import sys;from portable_deck.cli import main;main({args!r});assert 'tkinter' not in sys.modules"
        result = subprocess.run([sys.executable, '-B', '-c', script], input='show\nquit\n', text=True,
                                capture_output=True, timeout=30, cwd=Path(__file__).resolve().parents[2])
        self.assertEqual(result.returncode, 0, result.stderr)
        lines = [json.loads(line) for line in result.stdout.splitlines()]
        view = next(line['view'] for line in lines if line['type'] == 'view')
        self.assertIsNone(view['table']['cards'][0]['card'])
        self.assertIsNotNone(view['table']['cards'][1]['card'])
        for bad in [args + ['--initial-table-cards', '3', 'main'],
                    ['--initial-table-slot', '1', '1', 'maybe'],
                    ['--initial-table-slot', '0', '1', 'down']]:
            with patch('sys.stderr', new_callable=io.StringIO):
                with self.assertRaises(SystemExit): main(bad)
