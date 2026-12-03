import copy
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from portable_deck.core.game import Game
from portable_deck.core.chipoptions import build_chip_options
from portable_deck.core.settingsvalidation import validate_settings
from portable_deck.app.sessionstorage import save_session, load_session
from portable_deck.app.settingspresets import save_preset, load_preset
from portable_deck.cli import CLIClient, main


class PotSplitTests(unittest.TestCase):
    def game(self, **options):
        g = Game(3, str(Path(__file__).resolve().parents[2] / 'decks/demodeck.json'),
                 enable_undo=True, enable_chip_accounts=options.pop('enable_chip_accounts', True),
                 allow_split_pot=options.pop('allow_split_pot', True), **options)
        g.start(0)
        g.chip_pot = 100
        g.session.checkpoint_callback = Mock(return_value=None)
        return g

    def test_unequal_payout_is_atomic_and_one_undo(self):
        g = self.game()
        before = copy.deepcopy(g.capture_undo_state())
        result = g.session.execute('split_pot', payouts=[[0, 60], [2, 25]])
        self.assertTrue(result.success, result.message)
        self.assertEqual(g.chip_balances, [160, 100, 125])
        self.assertEqual(g.chip_pot, 15)
        self.assertEqual(sum(g.chip_balances) + g.chip_pot, 400)
        self.assertEqual(len(g.undo_stack), 1)
        g.session.checkpoint_callback.assert_called_once_with(g)
        self.assertIn('60', g.game_log[-1])
        self.assertIn('25', g.game_log[-1])
        self.assertTrue(g.session.undo())
        self.assertEqual(g.capture_undo_state(), before)

    def test_invalid_distributions_have_no_side_effects(self):
        for payouts in [None, [], [[0, 20]], [[0, 20], [0, 30]], [[0, 70], [1, 31]],
                        [[False, 10], [2, 20]], [[-1, 10], [2, 20]], [[3, 10], [2, 20]],
                        [[0, 0], [1, 20]], [[0, -1], [1, 20]], [[0, True], [1, 20]],
                        [[0, 1.5], [1, 20]], [[0, '10'], [1, 20]], [[0], [1, 20]],
                        {'0': 20, '1': 30}]:
            with self.subTest(payouts=payouts):
                g = self.game()
                before = copy.deepcopy(g.capture_undo_state())
                self.assertFalse(g.session.execute('split_pot', payouts=payouts).success)
                self.assertEqual(g.capture_undo_state(), before)
                g.session.checkpoint_callback.assert_not_called()

    def test_disabled_and_pending_guards(self):
        for options in [dict(allow_split_pot=False), dict(enable_chip_accounts=False)]:
            g = self.game(**options)
            self.assertFalse(build_chip_options(g).split_pot.allowed)
            self.assertFalse(g.session.execute('split_pot', payouts=[[0, 10], [1, 20]]).success)
        g = self.game(require_pot_withdrawal_confirmation=True)
        self.assertTrue(g.session.execute('split_pot', payouts=[[0, 10], [1, 20]]).success)
        for action, kwargs in [('split_pot', dict(payouts=[[0, 10], [1, 20]])),
                               ('take_pot', dict(player_index=0)), ('play_chips', dict(amount=1))]:
            self.assertFalse(g.session.execute(action, **kwargs).success)

    def test_every_voter_approves_fixed_detached_distribution(self):
        g = self.game(require_pot_withdrawal_confirmation=True)
        payouts = [[0, 60], [2, 25]]
        self.assertTrue(g.session.execute('split_pot', payouts=payouts).success)
        payouts[0][1] = 99
        self.assertEqual(g.chip_balances, [100, 100, 100])
        g.session.execute('end_turn')
        prompt = g.pot_confirmation_notification()
        self.assertEqual(prompt.payouts, ((0, 60), (2, 25)))
        self.assertEqual(prompt.amount, 85)
        self.assertIn('remaining pot: 15', prompt.message)
        self.assertTrue(g.session.execute('confirm_pot', approved=True).success)
        self.assertEqual(g.chip_pot, 100)
        g.session.execute('end_turn')
        self.assertTrue(g.session.execute('confirm_pot', approved=True).success)
        self.assertEqual(g.chip_balances, [160, 100, 125])
        self.assertEqual(g.chip_pot, 15)
        self.assertTrue(g.session.undo())
        self.assertEqual(g.chip_pot, 100)
        self.assertIsNotNone(g.pending_pot_withdrawal)

    def test_stale_funds_and_rejection_leave_accounts_untouched(self):
        g = self.game(require_pot_withdrawal_confirmation=True)
        g.session.execute('split_pot', payouts=[[0, 60], [2, 25]])
        g.session.execute('end_turn')
        g.chip_pot = 70
        before = copy.deepcopy(g.capture_undo_state())
        result = g.session.execute('confirm_pot', approved=True)
        self.assertFalse(result.success)
        self.assertEqual(result.code, 'insufficient_pot')
        self.assertEqual(g.capture_undo_state(), before)
        self.assertTrue(g.session.execute('confirm_pot', approved=False).success)
        self.assertIsNone(g.pending_pot_withdrawal)
        self.assertEqual(g.chip_balances, [100, 100, 100])
        self.assertEqual(g.chip_pot, 70)

    def test_shared_account_adds_each_share_and_full_split_ignores_bet_minimum(self):
        g = self.game(minimum_bet=50, enable_roles_teams=True, enable_teams=True,
                      team_count=2, player_teams=['team_1', 'team_1', 'team_2'], share_team_chips=True)
        total = sum(g.chip_balances) + g.chip_pot
        team_balance = g.chip_balance(0)
        other_balance = g.chip_balance(2)
        result = g.session.execute('split_pot', payouts=[[0, 10], [1, 20], [2, 70]])
        self.assertTrue(result.success, result.message)
        self.assertEqual(g.chip_balance(0), team_balance + 30)
        self.assertEqual(g.chip_balance(1), team_balance + 30)
        self.assertEqual(g.chip_balance(2), other_balance + 70)
        self.assertEqual(g.chip_pot, 0)
        self.assertEqual(sum(g.chip_balances) + g.chip_pot, total)

    def test_failed_event_rolls_back_all_recipients(self):
        g = self.game()
        before = copy.deepcopy(g.capture_undo_state())
        with patch.object(g, 'record_event', side_effect=ValueError('event failure')):
            self.assertFalse(g.session.execute('split_pot', payouts=[[0, 60], [2, 25]]).success)
        self.assertEqual(g.capture_undo_state(), before)

    def test_save_resume_restart_presets_and_old_default(self):
        g = self.game(require_pot_withdrawal_confirmation=True)
        g.session.execute('split_pot', payouts=[[0, 60], [2, 25]])
        g.session.execute('end_turn')
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'session.json'
            save_session(g, path)
            loaded = load_session(Game, path)
            self.assertTrue(loaded.allow_split_pot)
            self.assertEqual(loaded.pot_confirmation_notification().payouts, ((0, 60), (2, 25)))
            loaded.session.execute('confirm_pot', approved=True)
            loaded.session.execute('end_turn')
            self.assertTrue(loaded.session.execute('confirm_pot', approved=True).success)
            self.assertEqual(loaded.chip_pot, 15)
            self.assertTrue(loaded.restart().allow_split_pot)
            data = json.loads(path.read_text(encoding='utf-8'))
            del data['allow_split_pot']
            path.write_text(json.dumps(data), encoding='utf-8')
            self.assertFalse(load_session(Game, path).allow_split_pot)
            data['pending_pot_withdrawal']['payouts'] = [[0, 100], [1, 100]]
            path.write_text(json.dumps(data), encoding='utf-8')
            with self.assertRaises(ValueError):
                load_session(Game, path)
            saved = save_preset(path, dict(num_players=3, enable_chip_accounts=True, allow_split_pot=True))
            self.assertTrue(load_preset(path, saved).settings['allow_split_pot'])
        with self.assertRaises(ValueError):
            self.game(allow_split_pot=1)
        with self.assertRaises(ValueError):
            validate_settings(dict(num_players=3, allow_split_pot=1))

    def test_cli_unequal_split_and_bad_arguments(self):
        g = self.game()
        client = CLIClient(g, output=io.StringIO())
        for line in ['split-pot', 'split-pot 1 40 2', 'split-pot 1 -1 2 20',
                     'split-pot 1 40 1 20', 'split-pot 1 60 2 50']:
            client.command(line)
            self.assertEqual(g.chip_pot, 100)
        client.command('split-pot 1 60 3 25')
        self.assertEqual(g.chip_balances, [160, 100, 125])
        self.assertEqual(g.chip_pot, 15)
        client.command('undo')
        self.assertEqual(g.chip_pot, 100)
        with patch('portable_deck.cli.run_cli') as run:
            main(['--split-pot', '--players', '3', '--hand', '0'])
        self.assertTrue(run.call_args.args[0].allow_split_pot)
        self.assertTrue(run.call_args.args[0].enable_chip_accounts)
