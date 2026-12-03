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
from portable_deck.core.piletransfer import take_personal_cards, transfer_source_view
from portable_deck.core.actionerrors import ActionValidationError
from portable_deck.core.playersessionview import build_player_session_view
from portable_deck.core.rulesoverview import build_rules_overview, format_rules_overview
from portable_deck.core.settingsvalidation import validate_settings
from portable_deck.app.sessionstorage import save_session, load_session
from portable_deck.app.settingspresets import save_preset, load_preset
from portable_deck.cli import CLIClient, main


class TakePersonalCardSelectionTests(unittest.TestCase):
    def game(self, **options):
        defaults = dict(enable_personal_piles=True, personal_pile_count=1, allow_take_personal_cards=True,
                        personal_pile_settings=[[{'access': 'everyone'}] for _ in range(3)], enable_undo=True)
        defaults.update(options)
        g = Game(3, str(Path(__file__).resolve().parents[2] / 'decks/demodeck.json'), **defaults)
        g.start(0)
        g.personal_piles[0][0] = ['SECRET_A', 'SECRET_B', 'SECRET_A', 'SECRET_D']
        g.players[0].hand = ['Existing 1', 'Existing 2']
        g.players[0].revealed_indices = {1}
        g.session.checkpoint_callback = Mock(return_value=None)
        return g

    def execute(self, g, **parameters):
        defaults = dict(owner=0, pile_index=0, card_indices=[2, 0])
        defaults.update(parameters)
        return g.session.execute('take_personal_cards', **defaults)

    def test_selected_duplicate_occurrences_append_in_source_order_with_one_undo(self):
        g = self.game()
        before = copy.deepcopy(g.capture_undo_state())
        total = Counter(g.players[0].hand + g.personal_piles[0][0])
        view = transfer_source_view(g, 0, 0, action='take_personal_cards')
        result = self.execute(g, expected_source=view.cards)
        self.assertTrue(result.success, result.message)
        self.assertEqual(result.value, 2)
        self.assertEqual(g.players[0].hand, ['Existing 1', 'Existing 2', 'SECRET_A', 'SECRET_A'])
        self.assertEqual(g.personal_piles[0][0], ['SECRET_B', 'SECRET_D'])
        self.assertEqual(g.players[0].revealed_indices, {1})
        self.assertEqual(g.cards_drawn_this_turn, before['cards_drawn_this_turn'])
        self.assertEqual(Counter(g.players[0].hand + g.personal_piles[0][0]), total)
        self.assertNotIn('SECRET', repr(result.events) + repr(result.messages))
        observer = json.dumps(asdict(build_player_session_view(g, 1)))
        self.assertNotIn('SECRET_A', observer)
        self.assertEqual(len(g.undo_stack), 1)
        g.session.checkpoint_callback.assert_called_once_with(g)
        self.assertTrue(g.session.undo())
        self.assertEqual(g.capture_undo_state(), before)

    def test_one_card_all_cards_and_single_accessible_pile(self):
        for indices in [[3], [0, 1, 2, 3]]:
            g = self.game(unequal_personal_piles=True, personal_pile_counts=[1, 0, 0])
            self.assertTrue(self.execute(g, card_indices=indices).success)
            self.assertEqual(len(g.personal_piles[0][0]), 4 - len(indices))
            self.assertEqual(len(g.players[0].hand), 2 + len(indices))
            self.assertFalse(g.allow_transfer_personal_cards)
            self.assertFalse(g.allow_take_whole_personal_pile)

    def test_invalid_indices_and_piles_do_not_move_anything(self):
        invalid = [dict(card_indices=value) for value in [None, [], [True], [-1], [4], [0, 0], ['0'], [0.0], {}]]
        invalid += [dict(owner=True), dict(owner=-1), dict(owner=3), dict(pile_index=False), dict(pile_index=1)]
        for parameters in invalid:
            g = self.game()
            before = copy.deepcopy(g.capture_undo_state())
            self.assertFalse(self.execute(g, **parameters).success, parameters)
            self.assertEqual(g.capture_undo_state(), before)
            g.session.checkpoint_callback.assert_not_called()

    def test_feature_parent_access_departure_and_pending_guards(self):
        for reason in ['feature', 'table', 'piles', 'actor', 'access', 'empty', 'score', 'pot', 'offer']:
            g = self.game()
            if reason == 'feature': g.allow_take_personal_cards = False
            elif reason == 'table': g.enable_table = False
            elif reason == 'piles': g.enable_personal_piles = False
            elif reason == 'actor': g.left_players = [0]
            elif reason == 'access': g.current_player_index = 1; g.personal_pile_settings[0][0]['access'] = 'owner'
            elif reason == 'empty': g.personal_piles[0][0].clear()
            elif reason == 'score': g.pending_point_request = dict(requester=1, confirmed_by=[])
            elif reason == 'pot': g.pending_pot_withdrawal = dict(requester=1, recipient=2, confirmed_by=[])
            else: g.pending_shared_offer = {'test': True}
            before = copy.deepcopy(g.capture_undo_state())
            self.assertFalse(self.execute(g).success, reason)
            self.assertEqual(g.capture_undo_state(), before)
        g = self.game(allow_take_personal_cards=False)
        with self.assertRaises(ActionValidationError): take_personal_cards(g, 0, 0, [0])
        self.assertTrue(g.session.execute('take_personal_pile', owner=0, pile_index=0).success)

    def test_stale_selection_is_rejected_after_source_changes(self):
        g = self.game()
        view = transfer_source_view(g, 0, 0, action='take_personal_cards')
        g.personal_piles[0][0].reverse()
        before = copy.deepcopy(g.capture_undo_state())
        self.assertEqual(self.execute(g, expected_source=view.cards).code, 'stale_pile')
        self.assertEqual(g.capture_undo_state(), before)
        g.session.checkpoint_callback.assert_not_called()

    def test_team_access_and_departed_source_are_honored(self):
        g = self.game(enable_roles_teams=True, enable_teams=True, team_count=2,
                      player_teams=['team_1', 'team_1', 'team_2'], enable_team_pile_access=True)
        g.current_player_index = 1
        g.personal_pile_settings[0][0]['access'] = 'team'
        self.assertTrue(self.execute(g).success)
        g.session.undo(); g.enable_team_pile_access = False
        self.assertFalse(self.execute(g).success)
        g = self.game(); g.current_player_index = 1; g.left_players = [0]
        self.assertTrue(self.execute(g).success)

    def test_failure_after_hand_update_restores_hand_pile_and_reveal_state(self):
        g = self.game()
        before = copy.deepcopy(g.capture_undo_state())
        with patch.object(g, 'record_event', side_effect=ValueError('event failed')):
            self.assertFalse(self.execute(g).success)
        self.assertEqual(g.capture_undo_state(), before)
        self.assertFalse(g.undo_stack)

    def test_committed_exchange_expires_in_same_action_and_undo_restores_it(self):
        g = self.game(enable_interactions=True, interaction_options={'request_card_exchange': True})
        g.players[1].hand = ['Other']
        self.assertTrue(g.session.execute('request_card_exchange', target=1, card_indices=[0]).success)
        before = copy.deepcopy(g.capture_undo_state())
        result = self.execute(g)
        self.assertTrue(result.success)
        self.assertIsNone(g.pending_card_exchange)
        self.assertEqual(result.events[-1]['action'], 'card_exchange_expired')
        self.assertTrue(g.session.undo())
        self.assertEqual(g.capture_undo_state(), before)

    def test_save_undo_restart_presets_rules_and_legacy_default(self):
        g = self.game(); before = copy.deepcopy(g.capture_undo_state())
        self.assertTrue(self.execute(g).success)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'save.json'; save_session(g, path)
            loaded = load_session(Game, path)
            self.assertTrue(loaded.allow_take_personal_cards)
            self.assertEqual(loaded.players[0].hand, g.players[0].hand)
            self.assertTrue(loaded.session.undo())
            self.assertEqual(loaded.capture_undo_state(), before)
            self.assertTrue(loaded.restart().allow_take_personal_cards)
            data = json.loads(path.read_text(encoding='utf-8')); del data['allow_take_personal_cards']
            path.write_text(json.dumps(data), encoding='utf-8')
            self.assertFalse(load_session(Game, path).allow_take_personal_cards)
            data['allow_take_personal_cards'] = 1
            path.write_text(json.dumps(data), encoding='utf-8')
            with self.assertRaises(ValueError): load_session(Game, path)
            values = dict(num_players=3, enable_personal_piles=True, allow_take_personal_cards=True)
            preset = Path(folder) / 'preset.json'
            self.assertTrue(load_preset(preset, save_preset(preset, values)).settings['allow_take_personal_cards'])
        self.assertIn('Take selected personal-pile cards', format_rules_overview(build_rules_overview(g)))
        with self.assertRaises(ValueError): self.game(allow_take_personal_cards=1)
        with self.assertRaises(ValueError): validate_settings(dict(values, allow_take_personal_cards=1))

    def test_cli_numbering_errors_handoff_flag_and_headless_operation(self):
        g = self.game(); out = io.StringIO(); client = CLIClient(g, out, structured=True, confirm_next_turn=True)
        for command in ['take-pile-cards', 'take-pile-cards 1 1 0', 'take-pile-cards 1 1 1 1']:
            client.command(command)
            self.assertEqual(len(g.personal_piles[0][0]), 4)
        client.command('end'); client.command('take-pile-cards 1 1 1 3')
        self.assertEqual(len(g.personal_piles[0][0]), 4)
        client.command('cancel'); client.command('take-pile-cards 1 1 1 3')
        self.assertEqual(g.personal_piles[0][0], ['SECRET_B', 'SECRET_D'])
        self.assertEqual(g.players[0].hand[-2:], ['SECRET_A', 'SECRET_A'])
        self.assertNotIn('SECRET', out.getvalue())
        args = ['--players', '2', '--hand', '0', '--take-personal-cards',
                '--initial-personal-pile', '1', '1', '4', 'main', '--json']
        with patch('portable_deck.cli.run_cli', return_value=0) as run: main(args)
        self.assertTrue(run.call_args.args[0].allow_take_personal_cards)
        self.assertFalse(run.call_args.args[0].allow_transfer_personal_cards)
        script = f"import sys;from portable_deck.cli import main;main({args!r});assert 'tkinter' not in sys.modules"
        result = subprocess.run([sys.executable, '-B', '-c', script],
                                input='take-pile-cards 1 1 1 3\nundo\nquit\n', text=True, capture_output=True,
                                timeout=30, cwd=Path(__file__).resolve().parents[2])
        self.assertEqual(result.returncode, 0, result.stderr)
        lines = [json.loads(line) for line in result.stdout.splitlines()]
        self.assertTrue(any(line.get('action') == 'take_personal_cards' and line['success'] for line in lines))
