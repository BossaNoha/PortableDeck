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

from portable_deck.core.game import Game
from portable_deck.core.piletransfer import discard_personal_cards, transfer_source_view
from portable_deck.core.actionerrors import ActionValidationError
from portable_deck.core.settingsvalidation import validate_settings
from portable_deck.core.rulesoverview import build_rules_overview, format_rules_overview
from portable_deck.app.sessionstorage import save_session, load_session
from portable_deck.app.settingspresets import save_preset, load_preset
from portable_deck.cli import CLIClient, main


class DiscardPersonalCardSelectionTests(unittest.TestCase):
    def game(self, **options):
        defaults = dict(enable_personal_piles=True, personal_pile_count=1, allow_discard_personal_cards=True,
                        shared_discard_pile_count=2, personal_discard_pile_count=2,
                        personal_pile_settings=[[{'access': 'everyone'}] for _ in range(3)], enable_undo=True)
        defaults.update(options)
        g = Game(3, str(Path(__file__).resolve().parents[2] / 'decks/demodeck.json'), **defaults)
        g.start(0)
        g.personal_piles[0][0] = ['SECRET_A', 'SECRET_B', 'SECRET_C', 'SECRET_D']
        g.discard_piles[1] = ['OLD_SHARED']
        g.personal_discard_piles[1][1] = ['OLD_PERSONAL']
        g.session.checkpoint_callback = Mock(return_value=None)
        return g

    def execute(self, g, **parameters):
        defaults = dict(owner=0, pile_index=0, card_indices=[2, 0], discard_pile_index=1, personal=False)
        defaults.update(parameters)
        return g.session.execute('discard_personal_cards', **defaults)

    def test_selected_cards_keep_source_and_discard_order_in_one_undo(self):
        for personal in [False, True]:
            g = self.game(); g.current_player_index = 1
            before = copy.deepcopy(g.capture_undo_state())
            target = g.personal_discard_piles[1][1] if personal else g.discard_piles[1]
            total = Counter(g.personal_piles[0][0] + target)
            view = transfer_source_view(g, 0, 0, action='discard_personal_cards')
            result = self.execute(g, personal=personal, expected_source=view.cards)
            self.assertTrue(result.success, result.message)
            self.assertEqual(result.value, 2)
            self.assertEqual(g.personal_piles[0][0], ['SECRET_B', 'SECRET_D'])
            self.assertEqual(target[-2:], ['SECRET_A', 'SECRET_C'])
            self.assertEqual(target[-1], 'SECRET_C')
            self.assertEqual(Counter(g.personal_piles[0][0] + target), total)
            self.assertEqual(g.personal_discard_piles[0], before['personal_discard_piles'][0])
            self.assertEqual([p.hand for p in g.players], [p['hand'] for p in before['players']])
            self.assertNotIn('SECRET', repr(result.events) + repr(result.messages))
            self.assertEqual(len(g.undo_stack), 1)
            g.session.checkpoint_callback.assert_called_once_with(g)
            self.assertTrue(g.session.undo())
            self.assertEqual(g.capture_undo_state(), before)

    def test_single_all_and_duplicate_occurrences_are_explicit_selections(self):
        for indices in [[3], [0, 1, 2, 3], [2, 0]]:
            g = self.game(); g.personal_piles[0][0] = ['A', 'B', 'A', 'D']
            self.assertTrue(self.execute(g, card_indices=indices).success)
            self.assertEqual(len(g.personal_piles[0][0]), 4 - len(indices))
            self.assertEqual(g.discard_piles[1][1:], [['A', 'B', 'A', 'D'][i] for i in sorted(indices)])
            self.assertFalse(g.allow_discard_whole_personal_pile)
            self.assertFalse(g.allow_take_personal_cards)

    def test_bad_source_indices_and_destinations_do_not_mutate(self):
        invalid = [dict(card_indices=value) for value in [None, [], [True], [-1], [4], [0, 0], ['0'], [0.0], {}]]
        invalid += [dict(owner=True), dict(owner=3), dict(pile_index=-1), dict(pile_index=1)]
        invalid += [dict(discard_pile_index=value) for value in [True, -1, 2, None, '1']]
        invalid += [dict(personal=value) for value in [None, 1, 'personal']]
        for parameters in invalid:
            g = self.game(); before = copy.deepcopy(g.capture_undo_state())
            self.assertFalse(self.execute(g, **parameters).success, parameters)
            self.assertEqual(g.capture_undo_state(), before)
            g.session.checkpoint_callback.assert_not_called()

    def test_parent_feature_access_and_pending_guards(self):
        for reason in ['feature', 'table', 'piles', 'discard', 'actor', 'access', 'empty', 'score', 'pot', 'offer', 'no_destinations']:
            g = self.game()
            if reason == 'feature': g.allow_discard_personal_cards = False
            elif reason == 'table': g.enable_table = False
            elif reason == 'piles': g.enable_personal_piles = False
            elif reason == 'discard': g.enable_discard_pile = False
            elif reason == 'actor': g.left_players = [0]
            elif reason == 'access': g.current_player_index = 1; g.personal_pile_settings[0][0]['access'] = 'owner'
            elif reason == 'empty': g.personal_piles[0][0].clear()
            elif reason == 'score': g.pending_point_request = dict(requester=1, confirmed_by=[])
            elif reason == 'pot': g.pending_pot_withdrawal = dict(requester=1, recipient=2, confirmed_by=[])
            elif reason == 'offer': g.pending_shared_offer = {'test': True}
            else: g.discard_piles.clear(); g.personal_discard_piles[0].clear()
            before = copy.deepcopy(g.capture_undo_state())
            self.assertFalse(self.execute(g).success, reason)
            self.assertEqual(g.capture_undo_state(), before)
        g = self.game(allow_discard_personal_cards=False)
        with self.assertRaises(ActionValidationError): discard_personal_cards(g, 0, 0, [0])

    def test_changed_source_and_removed_destination_are_rechecked(self):
        g = self.game()
        view = transfer_source_view(g, 0, 0, action='discard_personal_cards')
        g.personal_piles[0][0].reverse()
        before = copy.deepcopy(g.capture_undo_state())
        self.assertEqual(self.execute(g, expected_source=view.cards).code, 'stale_pile')
        self.assertEqual(g.capture_undo_state(), before)
        g = self.game()
        g.personal_discard_pile_count = 1
        g.personal_discard_piles = [piles[:1] for piles in g.personal_discard_piles]
        before = copy.deepcopy(g.capture_undo_state())
        self.assertFalse(self.execute(g, personal=True).success)
        self.assertEqual(g.capture_undo_state(), before)

    def test_team_access_and_departed_source_remain_subject_to_access_rules(self):
        g = self.game(enable_roles_teams=True, enable_teams=True, team_count=2,
                      player_teams=['team_1', 'team_1', 'team_2'], enable_team_pile_access=True)
        g.current_player_index = 1; g.personal_pile_settings[0][0]['access'] = 'team'
        self.assertTrue(self.execute(g).success)
        g.session.undo(); g.enable_team_pile_access = False
        self.assertFalse(self.execute(g).success)
        g = self.game(); g.current_player_index = 1; g.left_players = [0]
        self.assertTrue(self.execute(g, personal=True).success)
        self.assertEqual(g.personal_discard_piles[1][1][-2:], ['SECRET_A', 'SECRET_C'])

    def test_failed_log_restores_source_and_destination(self):
        g = self.game(); before = copy.deepcopy(g.capture_undo_state())
        with patch.object(g, 'record_event', side_effect=ValueError('event failed')):
            self.assertFalse(self.execute(g).success)
        self.assertEqual(g.capture_undo_state(), before)
        self.assertFalse(g.undo_stack)

    def test_discard_does_not_change_hands_or_cancel_their_exchange(self):
        g = self.game(enable_interactions=True, interaction_options={'request_card_exchange': True})
        g.players[0].hand = ['Own']; g.players[1].hand = ['Other']
        self.assertTrue(g.session.execute('request_card_exchange', target=1, card_indices=[0]).success)
        pending = copy.deepcopy(g.pending_card_exchange)
        self.assertTrue(self.execute(g).success)
        self.assertEqual(g.pending_card_exchange, pending)
        self.assertEqual(g.players[0].hand, ['Own'])

    def test_save_undo_restart_presets_rules_and_legacy_default(self):
        g = self.game(); before = copy.deepcopy(g.capture_undo_state())
        self.assertTrue(self.execute(g).success)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'save.json'; save_session(g, path)
            loaded = load_session(Game, path)
            self.assertTrue(loaded.allow_discard_personal_cards)
            self.assertEqual(loaded.discard_piles, g.discard_piles)
            self.assertTrue(loaded.session.undo())
            self.assertEqual(loaded.capture_undo_state(), before)
            self.assertTrue(loaded.restart().allow_discard_personal_cards)
            data = json.loads(path.read_text(encoding='utf-8')); del data['allow_discard_personal_cards']
            path.write_text(json.dumps(data), encoding='utf-8')
            self.assertFalse(load_session(Game, path).allow_discard_personal_cards)
            data['allow_discard_personal_cards'] = 1
            path.write_text(json.dumps(data), encoding='utf-8')
            with self.assertRaises(ValueError): load_session(Game, path)
            values = dict(num_players=3, enable_personal_piles=True, allow_discard_personal_cards=True)
            preset = Path(folder) / 'preset.json'
            self.assertTrue(load_preset(preset, save_preset(preset, values)).settings['allow_discard_personal_cards'])
        self.assertIn('Discard selected personal-pile cards', format_rules_overview(build_rules_overview(g)))
        with self.assertRaises(ValueError): self.game(allow_discard_personal_cards=1)
        with self.assertRaises(ValueError): validate_settings(dict(values, allow_discard_personal_cards=1))

    def test_cli_numbering_destination_selection_handoff_and_headless_operation(self):
        g = self.game(); out = io.StringIO(); client = CLIClient(g, out, structured=True, confirm_next_turn=True)
        for command in ['discard-pile-cards', 'discard-pile-cards 1 1 unknown 1 1',
                        'discard-pile-cards 1 1 shared 1 0', 'discard-pile-cards 1 1 shared 1 1 1']:
            client.command(command)
            self.assertEqual(len(g.personal_piles[0][0]), 4)
        client.command('end'); client.command('discard-pile-cards 1 1 shared 2 1 3')
        self.assertEqual(len(g.personal_piles[0][0]), 4)
        client.command('cancel'); client.command('discard-pile-cards 1 1 shared 2 1 3')
        self.assertEqual(g.discard_piles[1][-2:], ['SECRET_A', 'SECRET_C'])
        self.assertNotIn('SECRET', out.getvalue())
        args = ['--players', '2', '--hand', '0', '--discard-personal-cards', '--personal-discards', '1',
                '--initial-personal-pile', '1', '1', '4', 'main', '--json']
        with patch('portable_deck.cli.run_cli', return_value=0) as run: main(args)
        self.assertTrue(run.call_args.args[0].allow_discard_personal_cards)
        self.assertFalse(run.call_args.args[0].allow_take_personal_cards)
        script = f"import sys;from portable_deck.cli import main;main({args!r});assert 'tkinter' not in sys.modules"
        result = subprocess.run([sys.executable, '-B', '-c', script],
                                input='discard-pile-cards 1 1 personal 1 1 3\nundo\nquit\n', text=True,
                                capture_output=True, timeout=30, cwd=Path(__file__).resolve().parents[2])
        self.assertEqual(result.returncode, 0, result.stderr)
        lines = [json.loads(line) for line in result.stdout.splitlines()]
        self.assertTrue(any(line.get('action') == 'discard_personal_cards' and line['success'] for line in lines))
