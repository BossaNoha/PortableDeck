import copy
import io
import json
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from unittest.mock import Mock, patch

from portable_deck.core.deck import Deck
from portable_deck.core.game import Game
from portable_deck.core.selectionsnapshot import build_selection_snapshot
from portable_deck.core.settingsvalidation import validate_settings
from portable_deck.core.rulesoverview import build_rules_overview, format_rules_overview
from portable_deck.app.sessionstorage import save_session, load_session
from portable_deck.app.settingspresets import save_preset, load_preset
from portable_deck.cli import CLIClient, main


class NewDealTests(unittest.TestCase):
    def game(self, **options):
        g = Game(3, Deck.from_definition({'types': ['Private'], 'cards': [list(range(1, 33))]}, path='embedded-test.json'),
                 enable_undo=True, enable_special_actions=options.pop('enable_special_actions', True),
                 allow_new_deal=options.pop('allow_new_deal', True), **options)
        g.start(2)
        g.session.checkpoint_callback = Mock(return_value=None)
        return g

    def inventory(self, g):
        cards = [card for p in g.players for card in p.hand]
        cards += [card for pile in g.draw_piles.view() for card in g.draw_piles.get(pile.id).cards]
        cards += [card for _, pile in g.all_discard_piles() for card in pile]
        cards += [item['card'] for item in g.table_cards]
        cards += [card for piles in g.personal_piles for pile in piles for card in pile]
        return Counter(cards)

    def test_new_deal_preserves_match_state_history_and_one_undo(self):
        g = self.game(enable_chip_accounts=True, score_enabled=True,
                      reset_chip_accounts_on_restart=True, enable_roles_teams=True,
                      enable_teams=True, team_count=2, player_teams=['team_1', 'team_1', 'team_2'])
        g.scores = [12, 23, 34]
        g.team_scores = {'team_1': 40, 'team_2': 50}
        g.chip_balances = [70, 90, 110]
        g.chip_pot = 30
        g.turn_direction = -1
        g.score_alerts_seen = {'0': []}
        g.players[0].revealed_indices = {0}
        g.session.execute('draw_card')
        g.session.execute('play_card', card_index=0)
        g.session.execute('discard_card', card_index=0)
        before = copy.deepcopy(g.capture_undo_state())
        stack_size = len(g.undo_stack)
        g.session.checkpoint_callback.reset_mock()
        inventory = self.inventory(g)
        result = g.session.execute('new_deal')
        self.assertTrue(result.success, result.message)
        self.assertEqual([len(p.hand) for p in g.players], [2, 2, 2])
        self.assertFalse(any(p.revealed_indices for p in g.players))
        self.assertFalse(g.table_cards)
        self.assertFalse(g.discard_pile)
        self.assertEqual(self.inventory(g), inventory)
        for field in ['scores', 'team_scores', 'chip_balances', 'chip_pot', 'turn_direction', 'score_alerts_seen']:
            self.assertEqual(g.capture_undo_state()[field], before[field])
        self.assertEqual(g.history[:len(before['history'])], before['history'])
        self.assertEqual(g.game_log[:len(before['game_log'])], before['game_log'])
        self.assertEqual(g.history[-2]['action'], 'draw_multiple')
        self.assertEqual(g.history[-1]['action'], 'new_deal_started')
        self.assertEqual(g.cards_drawn_this_turn, 0)
        self.assertNotIn('of Private', json.dumps([result.events, result.messages]))
        self.assertEqual(len(g.undo_stack), stack_size + 1)
        g.session.checkpoint_callback.assert_called_once_with(g)
        self.assertTrue(g.session.undo())
        self.assertEqual(g.capture_undo_state(), before)

    def test_configured_sources_personal_table_discard_and_independent_sets_refill(self):
        g = self.game(enable_draw_pile_setup=True,
                      draw_pile_setup=[dict(id='split', name='Split', owner=None, count=10),
                                       dict(id='own', name='Own', owner=1, count=5, mode='independent',
                                            definition={'types': ['Own'], 'cards': [[1, 2, 3, 4, 5]]})],
                      deal_starting_hands_from_piles=True, initial_hand_sources=['split', 'own', 'main'],
                      enable_personal_piles=True, personal_pile_count=1, enable_initial_personal_piles=True,
                      initial_personal_piles=[dict(owner=0, pile=0, count=2, source='split')],
                      enable_initial_table_cards=True, initial_table_card_count=2,
                      enable_initial_discard_piles=True,
                      initial_discard_piles=[dict(pile=0, count=2, source='main')])
        inventory = self.inventory(g)
        g.session.execute('draw_card', draw_pile_id='split')
        g.session.execute('draw_card', draw_pile_id='own')
        g.session.execute('play_card', card_index=0)
        self.assertTrue(g.session.execute('new_deal').success)
        self.assertEqual([len(p.hand) for p in g.players], [2, 2, 2])
        self.assertTrue(all(card.endswith('of Own') for card in g.players[1].hand))
        self.assertEqual(len(g.draw_piles.get('own').cards), 3)
        self.assertEqual(len(g.draw_piles.get('split').cards), 6)
        self.assertEqual(len(g.personal_piles[0][0]), 2)
        self.assertEqual(len(g.table_cards), 2)
        self.assertEqual(len(g.discard_pile), 2)
        self.assertEqual(self.inventory(g), inventory)

    def test_departed_players_stay_out_individual_hands_and_bonus_are_respected(self):
        g = self.game(enable_individual_initial_hands=True, initial_hand_counts=[1, 3, 2],
                      starting_player_mode='chosen', starting_player_index=2, starting_player_extra_cards=2)
        g.left_players = [2]
        g.current_player_index = 0
        inventory = self.inventory(g)
        self.assertTrue(g.session.execute('new_deal').success)
        self.assertEqual(g.left_players, [2])
        self.assertEqual([len(p.hand) for p in g.players], [3, 3, 0])
        self.assertEqual(g.current_player_index, 0)
        self.assertEqual(g.round_start_player_index, 0)
        self.assertEqual(g.initial_hand_counts, [1, 3, 2])
        self.assertEqual(self.inventory(g), inventory)

    def test_rotation_skips_departed_and_undo_restores_round_boundary(self):
        g = self.game(rotate_starting_player_on_restart=True)
        g.left_players = [1]
        before = copy.deepcopy(g.capture_undo_state())
        self.assertTrue(g.session.execute('new_deal').success)
        self.assertEqual((g.current_player_index, g.round_start_player_index), (2, 2))
        self.assertTrue(g.session.undo())
        self.assertEqual(g.capture_undo_state(), before)
        self.assertTrue(g.session.execute('new_deal').success)
        self.assertEqual(g.current_player_index, 2)
        self.assertTrue(g.session.execute('new_deal').success)
        self.assertEqual(g.current_player_index, 0)

    def test_random_starter_uses_only_active_players(self):
        g = self.game(starting_player_mode='random')
        g.current_player_index = 0
        g.left_players = [1]
        with patch('portable_deck.core.newdeal.random.choice', return_value=2) as choose:
            self.assertTrue(g.session.execute('new_deal').success)
        choose.assert_called_once_with([0, 2])
        self.assertEqual(g.current_player_index, 2)

    def test_parent_feature_and_pending_requests_block_without_changes(self):
        for reason in ['parent', 'feature', 'score', 'pot', 'exchange', 'offer', 'left', 'all_left']:
            g = self.game()
            if reason == 'parent': g.enable_special_actions = False
            elif reason == 'feature': g.allow_new_deal = False
            elif reason == 'score': g.pending_point_request = dict(requester=0, confirmed_by=[])
            elif reason == 'pot': g.pending_pot_withdrawal = dict(requester=0, recipient=1, confirmed_by=[])
            elif reason == 'exchange': g.pending_card_exchange = {'test': True}
            elif reason == 'offer': g.pending_shared_offer = {'test': True}
            elif reason == 'left': g.left_players = [0]
            else: g.left_players = [0, 1, 2]
            before = copy.deepcopy(g.capture_undo_state())
            self.assertFalse(g.session.execute('new_deal').success, reason)
            self.assertEqual(g.capture_undo_state(), before)
            g.session.checkpoint_callback.assert_not_called()

    def test_prepare_or_final_event_failure_restores_everything(self):
        g = self.game(rotate_starting_player_on_restart=True)
        before = copy.deepcopy(g.capture_undo_state())
        with patch.object(g, 'record_event', side_effect=ValueError('event failed')):
            self.assertFalse(g.session.execute('new_deal').success)
        self.assertEqual(g.capture_undo_state(), before)
        g.enable_initial_table_cards = True
        g.initial_table_card_count = 100
        before = copy.deepcopy(g.capture_undo_state())
        self.assertFalse(g.session.execute('new_deal').success)
        self.assertEqual(g.capture_undo_state(), before)
        self.assertFalse(g.undo_stack)

    def test_selection_and_private_previews_expire_on_new_deal(self):
        g = self.game(allow_search_draw_pile=True, allow_peek_draw_pile=True, allow_reorder_draw_peek=True)
        snapshot = build_selection_snapshot(g)
        search = g.session.execute('search_draw_pile').value
        peek = g.session.execute('peek_draw_pile', count=2).value
        self.assertTrue(g.session.execute('new_deal').success)
        self.assertNotEqual(build_selection_snapshot(g).hand_revision, snapshot.hand_revision)
        self.assertNotEqual(build_selection_snapshot(g).table_revision, snapshot.table_revision)
        self.assertFalse(g.session.execute('take_searched_card', preview_token=search.token, card_index=0).success)
        self.assertFalse(g.session.execute('reorder_draw_peek', preview_token=peek.token, order=[1, 0]).success)

    def test_saved_new_deal_undo_settings_and_embedded_deck_without_files(self):
        g = self.game(rotate_starting_player_on_restart=True)
        g.scores = [10, 20, 30]
        g.session.execute('draw_card')
        before = copy.deepcopy(g.capture_undo_state())
        with patch('builtins.open', side_effect=OSError('no external deck access')):
            self.assertTrue(g.session.execute('new_deal').success)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'save.json'
            save_session(g, path)
            loaded = load_session(Game, path)
            self.assertTrue(loaded.allow_new_deal)
            self.assertEqual(loaded.round_start_player_index, 1)
            self.assertTrue(loaded.session.undo())
            self.assertEqual(loaded.capture_undo_state(), before)
            self.assertTrue(loaded.restart().allow_new_deal)
            data = json.loads(path.read_text(encoding='utf-8'))
            del data['allow_new_deal']
            path.write_text(json.dumps(data), encoding='utf-8')
            self.assertFalse(load_session(Game, path).allow_new_deal)
            data['allow_new_deal'] = 1
            path.write_text(json.dumps(data), encoding='utf-8')
            with self.assertRaises(ValueError): load_session(Game, path)
            values = dict(num_players=3, enable_special_actions=True, allow_new_deal=True)
            preset = Path(folder) / 'preset.json'
            self.assertTrue(load_preset(preset, save_preset(preset, values)).settings['allow_new_deal'])
        self.assertIn('New deal retaining', format_rules_overview(build_rules_overview(g)))
        with self.assertRaises(ValueError): self.game(allow_new_deal=1)
        with self.assertRaises(ValueError): validate_settings(dict(values, allow_new_deal=1))

    def test_cli_new_deal_hides_new_hand_until_ready_and_cannot_cancel_reveal(self):
        g = self.game(rotate_starting_player_on_restart=True)
        out = io.StringIO()
        client = CLIClient(g, out, structured=True, confirm_next_turn=True)
        client.turn_work()
        before = g.capture_undo_state()
        client.command('new-deal')
        self.assertEqual(g.current_player_index, 1)
        self.assertTrue(client.turn_flow.pending)
        size = len(out.getvalue())
        for command in ['show', 'draw', 'new-deal', 'cancel']:
            client.command(command)
            self.assertTrue(client.turn_flow.pending)
        self.assertNotIn('of Private', out.getvalue()[size:])
        client.command('ready')
        self.assertFalse(client.turn_flow.pending)
        self.assertEqual(g.current_player_index, 1)
        client.command('undo')
        self.assertEqual(g.capture_undo_state(), before)
        lines = [json.loads(line) for line in out.getvalue().splitlines()]
        self.assertTrue(any(line.get('code') == 'handoff_required' for line in lines))

    def test_cli_flag_and_headless_operation(self):
        args = ['--players', '2', '--hand', '2', '--new-deal', '--json']
        with patch('portable_deck.cli.run_cli', return_value=0) as run: main(args)
        self.assertTrue(run.call_args.args[0].allow_new_deal)
        script = f"import sys;from portable_deck.cli import main;main({args!r});assert 'tkinter' not in sys.modules"
        result = subprocess.run([sys.executable, '-B', '-c', script],
                                input='draw\nnew-deal\nundo\nquit\n', text=True, capture_output=True,
                                timeout=30, cwd=Path(__file__).resolve().parents[1])
        self.assertEqual(result.returncode, 0, result.stderr)
        lines = [json.loads(line) for line in result.stdout.splitlines()]
        self.assertTrue(any(line.get('action') == 'new_deal' and line['success'] for line in lines))
