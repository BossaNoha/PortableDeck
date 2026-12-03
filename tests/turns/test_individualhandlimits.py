import copy
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from portable_deck.core.game import Game
from portable_deck.core.handlimit import effective_end_turn_hand_limit
from portable_deck.core.sessionstatus import build_session_status
from portable_deck.core.settingsvalidation import validate_settings
from portable_deck.core.rulesoverview import build_rules_overview, format_rules_overview
from portable_deck.app.turnhandoff import TurnHandoffController
from portable_deck.app.configurationinfo import configuration_values
from portable_deck.app.sessionstorage import save_session, load_session
from portable_deck.app.settingspresets import save_preset, load_preset
from portable_deck.cli import CLIClient, main


class IndividualHandLimitTests(unittest.TestCase):
    def game(self, **options):
        defaults = dict(enable_end_turn_hand_limit=True, end_turn_hand_limit=2,
                        enable_individual_hand_limits=True, individual_hand_limits=[0, None, 4],
                        enable_undo=True, allow_choose_next_player=True, allow_skip_next_player=True)
        defaults.update(options)
        g = Game(3, str(Path(__file__).resolve().parents[2] / 'decks/demodeck.json'), **defaults)
        g.start(0)
        g.players[0].hand = ['SECRET_A']
        g.players[1].hand = ['SECRET_B'] * 3
        g.players[2].hand = ['SECRET_C'] * 3
        return g

    def test_override_zero_inheritance_and_larger_limit_apply_per_current_player(self):
        g = self.game()
        for actor, maximum, excess in [(0, 0, 1), (1, 2, 1), (2, 4, 0)]:
            g.current_player_index = actor
            self.assertEqual(effective_end_turn_hand_limit(g), maximum)
            status = build_session_status(g)
            self.assertEqual((status.end_turn_hand_limit, status.hand_limit_excess), (maximum, excess))
            self.assertEqual([p.end_turn_hand_limit for p in status.players], [0, 2, 4])
            self.assertEqual(g.session.end_turn_availability().allowed, excess == 0)
        self.assertTrue(g.session.execute('end_turn').success)
        self.assertEqual(g.current_player_index, 0)
        self.assertFalse(g.session.end_turn_availability().allowed)

    def test_every_turn_ending_mode_uses_outgoing_players_effective_limit(self):
        for parameters in [{}, dict(next_player=2), dict(next_player=0), dict(skip_next=True)]:
            g = self.game(); before = copy.deepcopy(g.capture_undo_state())
            result = g.session.execute('end_turn', **parameters)
            self.assertFalse(result.success)
            self.assertEqual(result.code, 'hand_limit_exceeded')
            self.assertIn('limit is 0', result.message)
            self.assertEqual(g.capture_undo_state(), before)
            self.assertNotIn('SECRET', repr(result))
            g.players[0].hand.clear()
            self.assertTrue(g.session.execute('end_turn', **parameters).success)

    def test_master_and_individual_switches_preserve_common_fallback(self):
        g = self.game(enable_individual_hand_limits=False)
        self.assertEqual([effective_end_turn_hand_limit(g, i) for i in range(3)], [2, 2, 2])
        g.enable_individual_hand_limits = True
        g.enable_end_turn_hand_limit = False
        self.assertEqual([effective_end_turn_hand_limit(g, i) for i in range(3)], [None, None, None])
        self.assertIsNone(build_session_status(g).end_turn_hand_limit)
        self.assertTrue(g.session.execute('end_turn').success)
        self.assertEqual(g.individual_hand_limits, [0, None, 4])
        g = self.game(); g.end_turn_hand_limit = 5
        self.assertEqual([effective_end_turn_hand_limit(g, i) for i in range(3)], [0, 5, 4])

    def test_invalid_lists_flags_and_copy_isolation(self):
        for limits in [None, [], [0], [0, None, 4, 5], {}, [True, None, 4], [-1, None, 4],
                       ['0', None, 4], [1.5, None, 4], [{}, None, 4]]:
            with self.assertRaises(ValueError): self.game(individual_hand_limits=limits)
            with self.assertRaises(ValueError):
                validate_settings(dict(num_players=3, enable_individual_hand_limits=True, individual_hand_limits=limits))
        with self.assertRaises(ValueError): self.game(enable_individual_hand_limits=1)
        limits = [0, None, 4]; g = self.game(individual_hand_limits=limits); limits[0] = 8
        self.assertEqual(g.individual_hand_limits, [0, None, 4])

    def test_leaving_is_not_blocked_by_an_individual_zero_limit(self):
        g = self.game(enable_player_leaving=True)
        self.assertTrue(g.session.execute('leave_session').success)
        self.assertEqual(g.left_players, [0])
        self.assertEqual(g.current_player_index, 1)
        self.assertEqual(effective_end_turn_hand_limit(g), 2)

    def test_handoff_confirmation_rechecks_correct_players_override(self):
        g = self.game(); g.current_player_index = 2
        flow = TurnHandoffController(g.session, enabled=True)
        flow.request(lambda: g.session.execute('end_turn'))
        g.players[2].hand.extend(['LATE', 'LATE'])
        result = flow.confirm()
        self.assertFalse(result.success)
        self.assertIn('limit is 4', result.message)
        self.assertEqual(g.current_player_index, 2)
        self.assertTrue(flow.cancel().success)

    def test_save_undo_restart_new_deal_presets_and_legacy_default(self):
        g = self.game(enable_special_actions=True, allow_new_deal=True)
        g.session.execute('discard_card', card_index=0); g.session.execute('end_turn')
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'save.json'; save_session(g, path)
            loaded = load_session(Game, path)
            self.assertTrue(loaded.enable_individual_hand_limits)
            self.assertEqual(loaded.individual_hand_limits, [0, None, 4])
            self.assertEqual(effective_end_turn_hand_limit(loaded), 2)
            self.assertTrue(loaded.session.undo()); self.assertTrue(loaded.session.undo())
            self.assertEqual(effective_end_turn_hand_limit(loaded), 0)
            self.assertFalse(loaded.session.end_turn_availability().allowed)
            self.assertEqual(loaded.restart().individual_hand_limits, [0, None, 4])
            self.assertTrue(loaded.session.execute('new_deal').success)
            self.assertEqual(loaded.individual_hand_limits, [0, None, 4])
            data = json.loads(path.read_text(encoding='utf-8'))
            del data['enable_individual_hand_limits']; del data['individual_hand_limits']
            path.write_text(json.dumps(data), encoding='utf-8')
            legacy = load_session(Game, path)
            self.assertFalse(legacy.enable_individual_hand_limits)
            self.assertEqual(effective_end_turn_hand_limit(legacy), 2)
            data['enable_individual_hand_limits'] = True; data['individual_hand_limits'] = [0, True, 4]
            path.write_text(json.dumps(data), encoding='utf-8')
            with self.assertRaises(ValueError): load_session(Game, path)
            settings = dict(num_players=3, enable_end_turn_hand_limit=True, enable_individual_hand_limits=True,
                            individual_hand_limits=[0, None, 4])
            preset = Path(folder) / 'preset.json'
            self.assertEqual(load_preset(preset, save_preset(preset, settings)).settings['individual_hand_limits'], [0, None, 4])

    def test_rules_and_configuration_metadata_include_effective_limits_without_cards(self):
        g = self.game()
        rules = format_rules_overview(build_rules_overview(g))
        self.assertIn('Individual hand limits', rules)
        for name, count in [('Player1', 0), ('Player2', 2), ('Player3', 4)]:
            self.assertIn(f'{name}: {count}', rules)
        self.assertNotIn('SECRET', rules)
        settings = dict(num_players=3, individual_hand_limits=[None, None, None])
        self.assertEqual(configuration_values(settings), configuration_values(dict(settings, individual_hand_limits=[])))
        self.assertNotEqual(configuration_values(settings), configuration_values(dict(settings, individual_hand_limits=[0, None, None])))

    def test_cli_partial_overrides_zero_and_headless_status(self):
        args = ['--players', '3', '--hand', '1', '--end-turn-hand-limit', '2',
                '--player-hand-limit', '1', '0', '--player-hand-limit', '3', '4', '--json']
        with patch('portable_deck.cli.run_cli', return_value=0) as run: main(args)
        g = run.call_args.args[0]
        self.assertEqual(g.individual_hand_limits, [0, None, 4])
        self.assertTrue(g.enable_end_turn_hand_limit and g.enable_individual_hand_limits)
        with patch('portable_deck.cli.run_cli', return_value=0) as run: main(['--player-hand-limit', '1', '0'])
        self.assertTrue(run.call_args.args[0].enable_end_turn_hand_limit)
        self.assertEqual(run.call_args.args[0].end_turn_hand_limit, 7)
        script = f"import sys;from portable_deck.cli import main;main({args!r});assert 'tkinter' not in sys.modules"
        result = subprocess.run([sys.executable, '-B', '-c', script],
                                input='show\nend\nplay 1\nend\nshow\nquit\n', text=True, capture_output=True,
                                timeout=30, cwd=Path(__file__).resolve().parents[2])
        self.assertEqual(result.returncode, 0, result.stderr)
        lines = [json.loads(line) for line in result.stdout.splitlines()]
        views = [line['view']['status'] for line in lines if line['type'] == 'view']
        self.assertEqual([view['end_turn_hand_limit'] for view in views], [0, 2])
        self.assertEqual([p['end_turn_hand_limit'] for p in views[0]['players']], [0, 2, 4])
        self.assertTrue(any(line.get('code') == 'hand_limit_exceeded' for line in lines))
        for extra in [['--player-hand-limit', '1', '2', '--player-hand-limit', '1', '3'],
                      ['--player-hand-limit', '4', '2'], ['--player-hand-limit', '0', '2'],
                      ['--player-hand-limit', '1', '-1'], ['--player-hand-limit', '1', 'true']]:
            with patch('sys.stderr', new_callable=io.StringIO):
                with self.assertRaises(SystemExit): main(['--players', '3'] + extra)
