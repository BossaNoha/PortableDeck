import copy
import io
import json
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from dataclasses import asdict
from pathlib import Path
from unittest.mock import Mock, patch

from portable_deck.core.game import Game
from portable_deck.core.cardexchange import card_exchange_view
from portable_deck.core.playersessionview import build_player_session_view
from portable_deck.app.sessionstorage import save_session, load_session
from portable_deck.app.settingspresets import save_preset, load_preset
from portable_deck.cli import CLIClient, main


class CardExchangeTests(unittest.TestCase):
    def game(self, **options):
        g = Game(3, str(Path(__file__).resolve().parents[2] / 'decks/demodeck.json'),
                 enable_undo=True, enable_interactions=options.pop('enable_interactions', True),
                 interaction_options=options.pop('interaction_options', {'request_card_exchange': True}),
                 **options)
        g.start(0)
        g.players[0].hand = ['PRIVATE_A', 'PRIVATE_B', 'PRIVATE_A']
        g.players[1].hand = ['PRIVATE_X', 'PRIVATE_Y', 'PRIVATE_Z']
        g.players[2].hand = ['PRIVATE_Q']
        g.session.checkpoint_callback = Mock(return_value=None)
        return g

    def offer(self, g, indices=None):
        result = g.session.execute('request_card_exchange', target=1,
                                   card_indices=[0, 2] if indices is None else indices)
        self.assertTrue(result.success, result.message)
        return g.pending_card_exchange['id']

    def respond(self, g, exchange_id, indices=None):
        result = g.session.execute('respond_card_exchange', exchange_id=exchange_id,
                                   card_indices=[1] if indices is None else indices)
        self.assertTrue(result.success, result.message)

    def test_unequal_exchange_waits_for_both_sides_then_swaps_atomically(self):
        g = self.game()
        g.players[0].revealed_indices = {0, 1, 2}
        g.players[1].revealed_indices = {1, 2}
        original = [list(p.hand) for p in g.players]
        total = Counter(card for p in g.players for card in p.hand)
        exchange_id = self.offer(g)
        self.assertEqual([p.hand for p in g.players], original)
        g.session.execute('end_turn')
        self.respond(g, exchange_id)
        self.assertEqual([p.hand for p in g.players], original)
        self.assertFalse(g.session.execute('accept_card_exchange', exchange_id=exchange_id).success)
        g.session.execute('end_turn')
        self.assertFalse(g.session.execute('accept_card_exchange', exchange_id=exchange_id).success)
        g.session.execute('end_turn')
        before = copy.deepcopy(g.capture_undo_state())
        undo_count = len(g.undo_stack)
        g.session.checkpoint_callback.reset_mock()
        result = g.session.execute('accept_card_exchange', exchange_id=exchange_id)
        self.assertTrue(result.success, result.message)
        self.assertEqual(g.players[0].hand, ['PRIVATE_B', 'PRIVATE_Y'])
        self.assertEqual(g.players[1].hand, ['PRIVATE_X', 'PRIVATE_Z', 'PRIVATE_A', 'PRIVATE_A'])
        self.assertEqual(g.players[0].revealed_indices, {0})
        self.assertEqual(g.players[1].revealed_indices, {1})
        self.assertEqual(Counter(card for p in g.players for card in p.hand), total)
        self.assertIsNone(g.pending_card_exchange)
        self.assertEqual(len(g.undo_stack), undo_count + 1)
        g.session.checkpoint_callback.assert_called_once_with(g)
        self.assertNotIn('PRIVATE', json.dumps([result.events, result.messages, g.history, g.game_log]))
        self.assertTrue(g.session.undo())
        self.assertEqual(g.capture_undo_state(), before)

    def test_private_views_only_disclose_offers_to_participants(self):
        g = self.game()
        self.offer(g)
        view = card_exchange_view(g)
        self.assertEqual(view.offered, ('PRIVATE_A', 'PRIVATE_A'))
        self.assertFalse(view.can_accept)
        g.session.execute('end_turn')
        view = card_exchange_view(g)
        self.assertTrue(view.can_respond)
        self.assertEqual(view.hand, tuple(g.players[1].hand))
        self.assertNotIn('PRIVATE_B', json.dumps(asdict(view)))
        g.session.execute('end_turn')
        public = json.dumps(asdict(card_exchange_view(g)))
        self.assertNotIn('PRIVATE', public)
        self.assertNotIn(g.pending_card_exchange['id'], public)
        observer = json.dumps(asdict(build_player_session_view(g, 2)))
        for card in ['PRIVATE_A', 'PRIVATE_B', 'PRIVATE_X', 'PRIVATE_Y', 'PRIVATE_Z']:
            self.assertNotIn(card, observer)

    def test_reject_or_cancel_at_either_stage_leaves_all_cards(self):
        for stage in ['offered', 'returned']:
            for actor in [0, 1]:
                g = self.game()
                exchange_id = self.offer(g)
                if stage == 'returned':
                    g.current_player_index = 1
                    self.respond(g, exchange_id)
                g.current_player_index = actor
                hands = [list(p.hand) for p in g.players]
                self.assertTrue(g.session.execute('cancel_card_exchange', exchange_id=exchange_id).success)
                self.assertEqual([p.hand for p in g.players], hands)
                self.assertIsNone(g.pending_card_exchange)
                self.assertTrue(g.session.undo())
                self.assertEqual(g.pending_card_exchange['stage'], stage)

    def test_invalid_targets_cards_and_disabled_options_do_not_mutate(self):
        for target in [None, False, -1, 0, 3, '1']:
            g = self.game()
            before = g.capture_undo_state()
            self.assertFalse(g.session.execute('request_card_exchange', target=target, card_indices=[0]).success)
            self.assertEqual(g.capture_undo_state(), before)
        for indices in [None, [], [True], [-1], [3], [0, 0], ['0'], [0.0]]:
            g = self.game()
            before = g.capture_undo_state()
            self.assertFalse(g.session.execute('request_card_exchange', target=1, card_indices=indices).success)
            self.assertEqual(g.capture_undo_state(), before)
            exchange_id = self.offer(g)
            g.current_player_index = 1
            before = g.capture_undo_state()
            self.assertFalse(g.session.execute('respond_card_exchange', exchange_id=exchange_id, card_indices=indices).success)
            self.assertEqual(g.capture_undo_state(), before)
        for options in [dict(enable_interactions=False), dict(interaction_options={})]:
            g = self.game(**options)
            self.assertFalse(g.session.execute('request_card_exchange', target=1, card_indices=[0]).success)

    def test_request_id_role_and_stage_are_revalidated(self):
        g = self.game()
        exchange_id = self.offer(g, [1])
        self.assertFalse(g.session.execute('request_card_exchange', target=2, card_indices=[0]).success)
        self.assertFalse(g.session.execute('accept_card_exchange', exchange_id=exchange_id).success)
        for actor in [0, 2]:
            g.current_player_index = actor
            self.assertFalse(g.session.execute('respond_card_exchange', exchange_id=exchange_id, card_indices=[0]).success)
        g.current_player_index = 1
        for token in [None, 'old', []]:
            self.assertFalse(g.session.execute('respond_card_exchange', exchange_id=token, card_indices=[0]).success)
        self.respond(g, exchange_id, [0])
        self.assertFalse(g.session.execute('respond_card_exchange', exchange_id=exchange_id, card_indices=[1]).success)
        g.current_player_index = 2
        self.assertFalse(g.session.execute('cancel_card_exchange', exchange_id=exchange_id).success)
        g.current_player_index = 0
        self.assertFalse(g.session.execute('accept_card_exchange', exchange_id='old').success)
        self.assertTrue(g.session.execute('accept_card_exchange', exchange_id=exchange_id).success)
        self.assertFalse(g.session.execute('accept_card_exchange', exchange_id=exchange_id).success)

    def test_hand_changes_expire_commitment_in_same_undo_action(self):
        for stage, actor in [('offered', 0), ('returned', 1)]:
            g = self.game()
            exchange_id = self.offer(g)
            if stage == 'returned':
                g.current_player_index = 1
                self.respond(g, exchange_id)
            g.current_player_index = actor
            before = copy.deepcopy(g.capture_undo_state())
            self.assertTrue(g.session.execute('draw_card').success)
            self.assertIsNone(g.pending_card_exchange)
            self.assertEqual(g.history[-1]['action'], 'card_exchange_expired')
            self.assertTrue(g.session.undo())
            self.assertEqual(g.capture_undo_state(), before)
        # Recipient may change their hand before making a return offer; it is not committed yet.
        g = self.game()
        exchange_id = self.offer(g)
        g.current_player_index = 1
        g.session.execute('draw_card')
        self.assertIsNotNone(g.pending_card_exchange)
        self.respond(g, exchange_id)

    def test_out_of_band_changes_and_pending_confirmations_reject_settlement(self):
        g = self.game()
        exchange_id = self.offer(g)
        g.current_player_index = 1
        self.respond(g, exchange_id)
        g.current_player_index = 0
        g.players[1].hand.reverse()
        before = g.capture_undo_state()
        result = g.session.execute('accept_card_exchange', exchange_id=exchange_id)
        self.assertFalse(result.success)
        self.assertEqual(result.code, 'stale_exchange')
        self.assertEqual(g.capture_undo_state(), before)
        self.assertTrue(g.session.execute('cancel_card_exchange', exchange_id=exchange_id).success)
        g = self.game()
        exchange_id = self.offer(g)
        g.current_player_index = 1
        g.pending_point_request = dict(requester=0, confirmed_by=[])
        self.assertFalse(g.session.execute('respond_card_exchange', exchange_id=exchange_id, card_indices=[0]).success)
        self.assertTrue(g.session.execute('cancel_card_exchange', exchange_id=exchange_id).success)

    def test_departure_expires_but_other_players_turns_do_not(self):
        g = self.game(enable_player_leaving=True)
        exchange_id = self.offer(g)
        g.session.execute('end_turn')
        g.session.execute('end_turn')
        g.session.execute('draw_card')
        self.assertEqual(g.pending_card_exchange['id'], exchange_id)
        g.session.execute('end_turn')
        self.assertTrue(g.session.execute('leave_session').success)
        self.assertIsNone(g.pending_card_exchange)

    def test_failure_after_transfers_rolls_back_both_hands_and_offer(self):
        g = self.game()
        exchange_id = self.offer(g)
        g.current_player_index = 1
        self.respond(g, exchange_id)
        g.current_player_index = 0
        before = copy.deepcopy(g.capture_undo_state())
        with patch.object(g, 'record_event', side_effect=ValueError('event failed')):
            self.assertFalse(g.session.execute('accept_card_exchange', exchange_id=exchange_id).success)
        self.assertEqual(g.capture_undo_state(), before)

    def test_save_resume_both_stages_and_restart_clear_pending(self):
        for stage in ['offered', 'returned']:
            g = self.game()
            exchange_id = self.offer(g)
            g.current_player_index = 1
            if stage == 'returned': self.respond(g, exchange_id)
            with tempfile.TemporaryDirectory() as folder:
                path = Path(folder) / 'save.json'
                save_session(g, path)
                loaded = load_session(Game, path)
                self.assertEqual(loaded.pending_card_exchange, g.pending_card_exchange)
                if stage == 'offered': self.respond(loaded, exchange_id)
                loaded.current_player_index = 0
                self.assertTrue(loaded.session.execute('accept_card_exchange', exchange_id=exchange_id).success)
                self.assertTrue(loaded.session.undo())
                restarted = loaded.restart()
                self.assertIsNone(restarted.pending_card_exchange)
                self.assertTrue(restarted.interaction_allowed('request_card_exchange'))
                data = json.loads(path.read_text(encoding='utf-8'))
                del data['pending_card_exchange']
                path.write_text(json.dumps(data), encoding='utf-8')
                self.assertIsNone(load_session(Game, path).pending_card_exchange)
                preset = Path(folder) / 'preset.json'
                settings = dict(num_players=3, enable_interactions=True, interaction_options={'request_card_exchange': True})
                self.assertTrue(load_preset(preset, save_preset(preset, settings)).settings['interaction_options']['request_card_exchange'])

    def test_invalid_saved_offers_are_rejected(self):
        g = self.game()
        self.offer(g)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'save.json'
            save_session(g, path)
            original = json.loads(path.read_text(encoding='utf-8'))
            for field, value in [('target', 0), ('target', False), ('stage', 'unknown'), ('offer_indices', [99]),
                                 ('offer_indices', [0, 0]), ('offer_hand', []), ('id', None)]:
                data = copy.deepcopy(original)
                data['pending_card_exchange'][field] = value
                path.write_text(json.dumps(data), encoding='utf-8')
                with self.assertRaises(ValueError): load_session(Game, path)

    def test_cli_exchange_private_view_and_confirmed_hotseat_flow(self):
        g = self.game()
        out = io.StringIO()
        client = CLIClient(g, out, structured=True, confirm_next_turn=True)
        client.command('exchange-offer 2 1 3')
        client.command('end')
        size = len(out.getvalue())
        client.command('exchange')
        self.assertNotIn('PRIVATE', out.getvalue()[size:])
        client.command('ready')
        client.command('exchange')
        client.command('exchange-return 2')
        self.assertEqual(g.players[0].hand, ['PRIVATE_A', 'PRIVATE_B', 'PRIVATE_A'])
        client.command('end'); client.command('ready')
        size = len(out.getvalue())
        client.command('exchange')
        self.assertNotIn('PRIVATE', out.getvalue()[size:])
        client.command('end'); client.command('ready')
        client.command('exchange'); client.command('exchange-accept')
        self.assertEqual(g.players[0].hand, ['PRIVATE_B', 'PRIVATE_Y'])
        public = [json.loads(line) for line in out.getvalue().splitlines() if json.loads(line)['type'] != 'private_card_exchange']
        self.assertNotIn('PRIVATE', json.dumps(public))
        client.command('undo')
        self.assertEqual(g.pending_card_exchange['stage'], 'returned')

    def test_cli_flag_and_headless_exchange(self):
        args = ['--players', '2', '--hand', '3', '--card-exchange', '--json']
        with patch('portable_deck.cli.run_cli', return_value=0) as run: main(args)
        self.assertTrue(run.call_args.args[0].interaction_allowed('request_card_exchange'))
        script = f"import sys;from portable_deck.cli import main;main({args!r});assert 'tkinter' not in sys.modules"
        result = subprocess.run([sys.executable, '-B', '-c', script],
                                input='exchange-offer 2 1\nend\nexchange\nexchange-return 2 3\nend\nexchange-accept\nundo\nquit\n',
                                text=True, capture_output=True, timeout=30, cwd=Path(__file__).resolve().parents[2])
        self.assertEqual(result.returncode, 0, result.stderr)
        lines = [json.loads(line) for line in result.stdout.splitlines()]
        self.assertTrue(any(line.get('action') == 'accept_card_exchange' and line['success'] for line in lines))
