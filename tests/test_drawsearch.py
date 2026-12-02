import copy
import io
import json
import subprocess
import sys
import tempfile
import unittest
from dataclasses import FrozenInstanceError, asdict
from pathlib import Path
from unittest.mock import Mock, patch

from portable_deck.core.game import Game
from portable_deck.core.drawsearch import search_draw_pile, take_searched_card
from portable_deck.core.actionerrors import ActionValidationError
from portable_deck.core.playersessionview import build_player_session_view
from portable_deck.core.rulesoverview import build_rules_overview, format_rules_overview
from portable_deck.core.settingsvalidation import validate_settings
from portable_deck.app.sessionstorage import save_session, load_session
from portable_deck.app.settingspresets import save_preset, load_preset
from portable_deck.cli import CLIClient, main


class DrawSearchTests(unittest.TestCase):
    def game(self, **options):
        game = Game(2, str(Path(__file__).resolve().parents[1] / 'decks/demodeck.json'),
                    enable_undo=True, enable_special_actions=options.pop('enable_special_actions', True),
                    allow_search_draw_pile=options.pop('allow_search_draw_pile', True), **options)
        game.start(0)
        game.deck.flat_deck = ['SECRET Red', 'SECRET Blue', 'SECRET Red', 'SECRET Green']
        game.session.checkpoint_callback = Mock(return_value=None)
        return game

    def search(self, game, **parameters):
        result = game.session.execute('search_draw_pile', **parameters)
        self.assertTrue(result.success, result.message)
        return result.value

    def take(self, game, view, index):
        return game.session.execute('take_searched_card', preview_token=view.token,
                                    card_index=index, draw_pile_id=view.draw_pile_id)

    def test_search_is_private_immutable_read_only_and_filters_names(self):
        g = self.game()
        before = copy.deepcopy(g.capture_undo_state())
        result = g.session.execute('search_draw_pile', query='  rED ')
        self.assertTrue(result.success)
        self.assertFalse(result.changed)
        self.assertEqual(result.value.cards, ('SECRET Red', 'SECRET Red'))
        self.assertTrue(result.value.token)
        self.assertEqual(result.events, ())
        self.assertEqual(result.messages, ())
        self.assertNotIn('SECRET', result.message)
        self.assertEqual(g.capture_undo_state(), before)
        self.assertFalse(g.undo_stack)
        g.session.checkpoint_callback.assert_not_called()
        with self.assertRaises(FrozenInstanceError):
            result.value.viewer = 1
        self.assertEqual(self.search(g, query='absent').cards, ())
        self.assertEqual(self.search(g).cards, tuple(g.deck.flat_deck))

    def test_selects_exact_duplicate_occurrence_keeps_other_order_and_one_undo(self):
        g = self.game()
        before = copy.deepcopy(g.capture_undo_state())
        view = self.search(g, query='red')
        result = self.take(g, view, 1)
        self.assertTrue(result.success, result.message)
        self.assertEqual(result.value, 'SECRET Red')
        self.assertEqual(g.deck.flat_deck, ['SECRET Red', 'SECRET Blue', 'SECRET Green'])
        self.assertEqual(g.players[0].hand, ['SECRET Red'])
        self.assertEqual(g.players[0].revealed_indices, set())
        self.assertEqual(g.cards_drawn_this_turn, 1)
        self.assertEqual(len(g.undo_stack), 1)
        g.session.checkpoint_callback.assert_called_once_with(g)
        public = json.dumps([g.history, g.game_log, asdict(build_player_session_view(g, 1)),
                             list(result.events), list(result.messages), result.message])
        self.assertNotIn('SECRET', public)
        self.assertTrue(g.session.undo())
        self.assertEqual(g.capture_undo_state(), before)
        self.assertFalse(self.take(g, view, 1).success)

    def test_sources_require_access_and_same_source_on_selection(self):
        g = self.game()
        for source, owner in [('shared', None), ('mine', 0), ('other', 1)]:
            g.draw_piles.add(source, source, ['PRIVATE_A', 'PRIVATE_B'], owner=owner)
        for source in ['main', 'shared', 'mine']:
            view = search_draw_pile(g, draw_pile_id=source)
            result = self.take(g, view, 1)
            self.assertTrue(result.success, result.message)
        for source in ['other', 'missing', None]:
            result = g.session.execute('search_draw_pile', draw_pile_id=source)
            self.assertFalse(result.success)
            self.assertIsNone(result.value)
        view = self.search(g)
        self.assertFalse(g.session.execute('take_searched_card', preview_token=view.token,
                                          card_index=0, draw_pile_id='mine').success)
        g.current_player_index = 1
        self.assertEqual(search_draw_pile(g, draw_pile_id='other').viewer, 1)

    def test_invalid_queries_indices_and_tokens_do_not_change_state(self):
        g = self.game()
        before = copy.deepcopy(g.capture_undo_state())
        for query in [None, 1, [], True]:
            self.assertFalse(g.session.execute('search_draw_pile', query=query).success)
        view = self.search(g, query='blue')
        for index in [None, True, False, -1, 1, '0', 0.0, []]:
            self.assertFalse(self.take(g, view, index).success)
        for token in [None, [], 'forged']:
            self.assertFalse(g.session.execute('take_searched_card', preview_token=token, card_index=0).success)
        self.assertEqual(g.capture_undo_state(), before)
        g.session.checkpoint_callback.assert_not_called()
        self.assertTrue(self.take(g, view, 0).success)

    def test_stale_search_after_turn_deck_event_new_search_and_undo(self):
        for change in ['turn', 'deck', 'event', 'search', 'undo']:
            with self.subTest(change=change):
                g = self.game()
                if change == 'undo':
                    g.session.execute('draw_card')
                view = self.search(g)
                if change == 'turn':
                    g.current_player_index = 1
                elif change == 'deck':
                    g.deck.flat_deck.reverse()
                elif change == 'event':
                    g.record_event({'player': 'test', 'action': 'test'})
                elif change == 'search':
                    self.search(g)
                else:
                    g.session.undo()
                before = copy.deepcopy(g.capture_undo_state())
                result = self.take(g, view, 0)
                self.assertFalse(result.success)
                self.assertEqual(result.code, 'stale_preview')
                self.assertEqual(g.capture_undo_state(), before)

    def test_feature_parent_pending_and_empty_guards_do_not_recycle(self):
        for reason in ['feature', 'parent', 'score', 'pot', 'left', 'offer', 'empty']:
            with self.subTest(reason=reason):
                g = self.game()
                view = self.search(g)
                if reason == 'feature': g.allow_search_draw_pile = False
                elif reason == 'parent': g.enable_special_actions = False
                elif reason == 'score': g.pending_point_request = dict(requester=0, confirmed_by=[])
                elif reason == 'pot': g.pending_pot_withdrawal = dict(requester=0, recipient=1, confirmed_by=[])
                elif reason == 'left': g.left_players.append(0)
                elif reason == 'offer': g.pending_shared_offer = {'test': True}
                else:
                    g.deck.flat_deck.clear()
                    g.discard_pile[:] = ['DISCARDED']
                    g.allow_recycle_discard_to_deck = True
                before = copy.deepcopy(g.capture_undo_state())
                self.assertFalse(g.session.execute('search_draw_pile').success)
                self.assertFalse(self.take(g, view, 0).success)
                self.assertEqual(g.capture_undo_state(), before)
        g = self.game(allow_search_draw_pile=False)
        with self.assertRaises(ActionValidationError): search_draw_pile(g)
        with self.assertRaises(ActionValidationError): take_searched_card(g, 'token', 0)

    def test_single_remaining_card_and_no_matches(self):
        g = self.game()
        g.deck.flat_deck = ['LAST']
        view = self.search(g, query='absent')
        self.assertFalse(self.take(g, view, 0).success)
        view = self.search(g, query='last')
        self.assertTrue(self.take(g, view, 0).success)
        self.assertEqual(g.deck.flat_deck, [])
        self.assertEqual(g.players[0].hand, ['LAST'])

    def test_failed_log_rolls_back_draw_and_hand(self):
        g = self.game()
        view = self.search(g)
        before = copy.deepcopy(g.capture_undo_state())
        with patch.object(g, 'record_event', side_effect=ValueError('event failed')):
            self.assertFalse(self.take(g, view, 0).success)
        self.assertEqual(g.capture_undo_state(), before)
        self.assertFalse(g.undo_stack)

    def test_saved_settings_draw_undo_restart_and_transient_preview(self):
        g = self.game()
        view = self.search(g, query='blue')
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'session.json'
            save_session(g, path)
            self.assertNotIn(view.token, path.read_text(encoding='utf-8'))
            loaded = load_session(Game, path)
            self.assertTrue(loaded.allow_search_draw_pile)
            self.assertFalse(self.take(loaded, view, 0).success)
            self.assertTrue(self.take(loaded, self.search(loaded, query='blue'), 0).success)
            save_session(loaded, path)
            restored = load_session(Game, path)
            self.assertEqual(restored.players[0].hand, ['SECRET Blue'])
            self.assertTrue(restored.session.undo())
            self.assertEqual(restored.deck.flat_deck, g.deck.flat_deck)
            self.assertTrue(restored.restart().allow_search_draw_pile)
            data = json.loads(path.read_text(encoding='utf-8'))
            del data['allow_search_draw_pile']
            path.write_text(json.dumps(data), encoding='utf-8')
            self.assertFalse(load_session(Game, path).allow_search_draw_pile)
            data['allow_search_draw_pile'] = 'true'
            path.write_text(json.dumps(data), encoding='utf-8')
            with self.assertRaises(ValueError): load_session(Game, path)
            values = dict(num_players=2, enable_special_actions=True, allow_search_draw_pile=True)
            preset = Path(folder) / 'preset.json'
            saved = save_preset(preset, values)
            self.assertTrue(load_preset(preset, saved).settings['allow_search_draw_pile'])
        self.assertIn('Privately search', format_rules_overview(build_rules_overview(g)))
        with self.assertRaises(ValueError): self.game(allow_search_draw_pile=1)
        with self.assertRaises(ValueError): validate_settings(dict(values, allow_search_draw_pile=1))

    def test_cli_private_filtered_results_selection_and_handoff(self):
        g = self.game()
        out = io.StringIO()
        client = CLIClient(g, out, structured=True, confirm_next_turn=True)
        client.command('take-search 1')
        self.assertFalse(g.players[0].hand)
        client.command('search-deck blue')
        lines = [json.loads(line) for line in out.getvalue().splitlines()]
        private = [line for line in lines if line['type'] == 'private_draw_search']
        self.assertEqual(private[-1]['preview']['cards'], ['SECRET Blue'])
        self.assertNotIn('SECRET', json.dumps([line for line in lines if line['type'] != 'private_draw_search']))
        client.command('take-search 1')
        self.assertEqual(g.players[0].hand, ['SECRET Blue'])
        client.command('undo')
        client.command('search-deck red')
        client.command('end')
        size = len(out.getvalue())
        client.command('search-deck')
        self.assertNotIn('SECRET', out.getvalue()[size:])
        client.command('ready')
        client.command('take-search 1')
        self.assertFalse(g.players[1].hand)

    def test_cli_flag_and_headless_operation(self):
        args = ['--players', '2', '--hand', '0', '--search-draw-pile', '--json']
        with patch('portable_deck.cli.run_cli', return_value=0) as run:
            main(args)
        self.assertTrue(run.call_args.args[0].enable_special_actions)
        self.assertTrue(run.call_args.args[0].allow_search_draw_pile)
        script = f"import sys;from portable_deck.cli import main;main({args!r});assert 'tkinter' not in sys.modules"
        result = subprocess.run([sys.executable, '-B', '-c', script],
                                input='search-deck\ntake-search 1\nundo\nquit\n', text=True,
                                capture_output=True, timeout=30, cwd=Path(__file__).resolve().parents[1])
        self.assertEqual(result.returncode, 0, result.stderr)
        messages = [json.loads(line) for line in result.stdout.splitlines()]
        self.assertTrue(any(line['type'] == 'private_draw_search' for line in messages))
        self.assertTrue(any(line.get('action') == 'take_searched_card' and line['success'] for line in messages))
