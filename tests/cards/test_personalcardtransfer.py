import copy
import io
import json
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from dataclasses import FrozenInstanceError
from pathlib import Path
from unittest.mock import Mock, patch

from portable_deck.core.game import Game
from portable_deck.core.piletransfer import transfer_source_view, transfer_personal_cards
from portable_deck.core.actionerrors import ActionValidationError
from portable_deck.core.settingsvalidation import validate_settings
from portable_deck.app.sessionstorage import save_session, load_session
from portable_deck.app.settingspresets import save_preset, load_preset
from portable_deck.cli import CLIClient, main


class PersonalCardTransferTests(unittest.TestCase):
    def game(self, **options):
        defaults = dict(enable_personal_piles=True, personal_pile_count=2, allow_transfer_personal_cards=True,
                        personal_pile_settings=[[{'access': 'everyone'}] * 2 for _ in range(3)], enable_undo=True)
        defaults.update(options)
        g = Game(3, str(Path(__file__).resolve().parents[2] / 'decks/demodeck.json'), **defaults)
        g.start(0)
        g.personal_piles[0][0] = ['SECRET_A', 'SECRET_B', 'SECRET_A', 'SECRET_D']
        g.personal_piles[1][0] = ['OLD']
        g.session.checkpoint_callback = Mock(return_value=None)
        return g

    def execute(self, g, **parameters):
        defaults = dict(source_owner=0, source_pile=0, target_owner=1, target_pile=0, card_indices=[2, 0])
        defaults.update(parameters)
        return g.session.execute('transfer_personal_cards', **defaults)

    def test_selected_duplicate_occurrences_preserve_both_orders_and_one_undo(self):
        for bottom in [False, True]:
            g = self.game()
            g.personal_pile_settings[1][0].update(ordered=True, order_by='time', new_card='bottom' if bottom else 'top')
            before = copy.deepcopy(g.capture_undo_state())
            total = Counter(g.personal_piles[0][0] + g.personal_piles[1][0])
            view = transfer_source_view(g, 0, 0)
            result = self.execute(g, expected_source=view.cards)
            self.assertTrue(result.success, result.message)
            self.assertEqual(result.value, 2)
            self.assertEqual(g.personal_piles[0][0], ['SECRET_B', 'SECRET_D'])
            self.assertEqual(g.personal_piles[1][0], ['SECRET_A', 'SECRET_A', 'OLD'] if bottom else ['OLD', 'SECRET_A', 'SECRET_A'])
            self.assertEqual(Counter(g.personal_piles[0][0] + g.personal_piles[1][0]), total)
            self.assertNotIn('SECRET', repr(result.events) + repr(result.messages))
            self.assertEqual(len(g.undo_stack), 1)
            g.session.checkpoint_callback.assert_called_once_with(g)
            self.assertTrue(g.session.undo())
            self.assertEqual(g.capture_undo_state(), before)

    def test_single_or_all_cards_are_valid_explicit_selections(self):
        for indices in [[3], [0, 1, 2, 3]]:
            g = self.game()
            self.assertTrue(self.execute(g, card_indices=indices).success)
            self.assertEqual(len(g.personal_piles[0][0]), 4 - len(indices))
            self.assertEqual(len(g.personal_piles[1][0]), 1 + len(indices))
            self.assertFalse(g.allow_transfer_personal_piles)

    def test_size_order_rejects_without_resorting_and_accepts_valid_subset(self):
        for direction in ['up', 'down']:
            g = self.game()
            g.personal_piles[0][0] = ['2 of Test', '3 of Test', '4 of Test']
            g.personal_pile_settings[1][0].update(ordered=True, order_by='size', size_order=direction)
            g.personal_piles[1][0] = ['5 of Test'] if direction == 'up' else ['1 of Test']
            before = copy.deepcopy(g.capture_undo_state())
            self.assertEqual(self.execute(g, card_indices=[0, 2]).code, 'ordering_conflict')
            self.assertEqual(g.capture_undo_state(), before)
            g.session.checkpoint_callback.assert_not_called()
            g.personal_piles[1][0] = ['1 of Test'] if direction == 'up' else ['5 of Test']
            indices = [0, 2] if direction == 'up' else [2]
            self.assertTrue(self.execute(g, card_indices=indices).success)

    def test_bad_indices_targets_and_missing_selection_leave_state_unchanged(self):
        invalid = [dict(card_indices=value) for value in [None, [], [True], [-1], [4], [0, 0], ['0'], [0.0], {}]]
        invalid += [dict(source_owner=True), dict(source_pile=-1), dict(target_owner=3),
                    dict(target_pile=False), dict(target_owner=0, target_pile=0)]
        for parameters in invalid:
            g = self.game()
            before = copy.deepcopy(g.capture_undo_state())
            self.assertFalse(self.execute(g, **parameters).success, parameters)
            self.assertEqual(g.capture_undo_state(), before)
            g.session.checkpoint_callback.assert_not_called()

    def test_feature_parent_access_departure_and_confirmation_guards(self):
        for reason in ['feature', 'table', 'piles', 'actor', 'target', 'source_access', 'target_access', 'empty', 'score', 'offer']:
            g = self.game()
            if reason == 'feature': g.allow_transfer_personal_cards = False
            elif reason == 'table': g.enable_table = False
            elif reason == 'piles': g.enable_personal_piles = False
            elif reason == 'actor': g.left_players = [0]
            elif reason == 'target': g.left_players = [1]
            elif reason == 'source_access': g.current_player_index = 2; g.personal_pile_settings[0][0]['access'] = 'owner'
            elif reason == 'target_access': g.personal_pile_settings[1][0]['access'] = 'owner'
            elif reason == 'empty': g.personal_piles[0][0].clear()
            elif reason == 'score': g.pending_point_request = dict(requester=1, confirmed_by=[])
            else: g.pending_shared_offer = {'test': True}
            before = copy.deepcopy(g.capture_undo_state())
            self.assertFalse(self.execute(g).success, reason)
            self.assertEqual(g.capture_undo_state(), before)
        g = self.game(allow_transfer_personal_cards=False)
        with self.assertRaises(ActionValidationError): transfer_personal_cards(g, 0, 0, 1, 0, [0])

    def test_source_view_is_immutable_and_stale_source_cannot_move_wrong_card(self):
        g = self.game()
        before = g.capture_undo_state()
        view = transfer_source_view(g, 0, 0)
        self.assertEqual(g.capture_undo_state(), before)
        with self.assertRaises(FrozenInstanceError): view.owner = 2
        g.personal_piles[0][0].reverse()
        before = copy.deepcopy(g.capture_undo_state())
        self.assertEqual(self.execute(g, expected_source=view.cards).code, 'stale_pile')
        self.assertEqual(g.capture_undo_state(), before)
        g.personal_pile_settings[1][0]['access'] = 'owner'
        with self.assertRaises(ActionValidationError): transfer_source_view(g, 1, 0)

    def test_team_access_and_departed_source_follow_existing_pile_rules(self):
        g = self.game(enable_roles_teams=True, enable_teams=True, team_count=2,
                      player_teams=['team_1', 'team_1', 'team_2'], enable_team_pile_access=True)
        g.personal_pile_settings[1][0]['access'] = 'team'
        self.assertTrue(self.execute(g).success)
        g.session.undo()
        g.enable_team_pile_access = False
        self.assertFalse(self.execute(g).success)
        g = self.game()
        g.left_players = [1]
        self.assertTrue(self.execute(g, source_owner=1, target_owner=0, target_pile=1, card_indices=[0]).success)

    def test_failed_log_rolls_back_both_piles(self):
        g = self.game()
        before = copy.deepcopy(g.capture_undo_state())
        with patch.object(g, 'record_event', side_effect=ValueError('event failed')):
            self.assertFalse(self.execute(g).success)
        self.assertEqual(g.capture_undo_state(), before)
        self.assertFalse(g.undo_stack)

    def test_save_undo_restart_presets_and_old_default(self):
        g = self.game()
        before = copy.deepcopy(g.capture_undo_state())
        self.assertTrue(self.execute(g).success)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'save.json'; save_session(g, path)
            loaded = load_session(Game, path)
            self.assertTrue(loaded.allow_transfer_personal_cards)
            self.assertEqual(loaded.personal_piles, g.personal_piles)
            self.assertTrue(loaded.session.undo())
            self.assertEqual(loaded.capture_undo_state(), before)
            self.assertTrue(loaded.restart().allow_transfer_personal_cards)
            data = json.loads(path.read_text(encoding='utf-8')); del data['allow_transfer_personal_cards']
            path.write_text(json.dumps(data), encoding='utf-8')
            self.assertFalse(load_session(Game, path).allow_transfer_personal_cards)
            data['allow_transfer_personal_cards'] = 1
            path.write_text(json.dumps(data), encoding='utf-8')
            with self.assertRaises(ValueError): load_session(Game, path)
            values = dict(num_players=3, enable_personal_piles=True, personal_pile_count=2, allow_transfer_personal_cards=True)
            preset = Path(folder) / 'preset.json'
            self.assertTrue(load_preset(preset, save_preset(preset, values)).settings['allow_transfer_personal_cards'])
        with self.assertRaises(ValueError): self.game(allow_transfer_personal_cards=1)
        with self.assertRaises(ValueError): validate_settings(dict(values, allow_transfer_personal_cards=1))

    def test_cli_card_numbers_headless_handoff_and_errors(self):
        g = self.game()
        out = io.StringIO(); client = CLIClient(g, out, structured=True, confirm_next_turn=True)
        for command in ['transfer-pile-cards', 'transfer-pile-cards 1 1 2 1 0', 'transfer-pile-cards 1 1 2 1 1 1']:
            client.command(command)
            self.assertEqual(len(g.personal_piles[0][0]), 4)
        client.command('end'); client.command('transfer-pile-cards 1 1 2 1 1 3')
        self.assertEqual(len(g.personal_piles[0][0]), 4)
        client.command('cancel'); client.command('transfer-pile-cards 1 1 2 1 1 3')
        self.assertEqual(g.personal_piles[0][0], ['SECRET_B', 'SECRET_D'])
        self.assertNotIn('SECRET', out.getvalue())
        args = ['--players', '2', '--hand', '0', '--transfer-personal-cards',
                '--initial-personal-pile', '1', '1', '4', 'main', '--json']
        with patch('portable_deck.cli.run_cli', return_value=0) as run: main(args)
        self.assertTrue(run.call_args.args[0].allow_transfer_personal_cards)
        script = f"import sys;from portable_deck.cli import main;main({args!r});assert 'tkinter' not in sys.modules"
        result = subprocess.run([sys.executable, '-B', '-c', script],
                                input='transfer-pile-cards 1 1 1 2 1 3\nundo\nquit\n', text=True,
                                capture_output=True, timeout=30, cwd=Path(__file__).resolve().parents[2])
        self.assertEqual(result.returncode, 0, result.stderr)
        lines = [json.loads(line) for line in result.stdout.splitlines()]
        self.assertTrue(any(line.get('action') == 'transfer_personal_cards' and line['success'] for line in lines))
