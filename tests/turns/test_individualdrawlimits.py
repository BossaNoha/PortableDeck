import copy
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tests.turns import test_turndrawlimit
from portable_deck.core.turndrawlimit import effective_turn_draw_limit
from portable_deck.core.sessionstatus import build_session_status
from portable_deck.core.settingsvalidation import validate_settings
from portable_deck.core.rulesoverview import build_rules_overview, format_rules_overview
from portable_deck.app.configurationinfo import configuration_values
from portable_deck.app.sessionstorage import save_session, load_session
from portable_deck.app.settingspresets import save_preset, load_preset
from portable_deck.core.game import Game
from portable_deck.cli import main


class IndividualDrawLimitTests(unittest.TestCase):
    def game(self, **options):
        defaults = dict(enable_individual_draw_limits=True, individual_draw_limits=[0, None, 4],
                        turn_draw_limit=2, allow_draw_from_discard=True)
        defaults.update(options)
        return test_turndrawlimit.TurnDrawLimitTests().game(**defaults)

    def test_zero_inheritance_and_larger_limit_follow_turn_and_undo(self):
        g = self.game()
        self.assertEqual([p.turn_draw_limit for p in build_session_status(g).players], [0, 2, 4])
        self.assertEqual(g.session.execute('draw_card').code, 'draw_limit_exceeded')
        self.assertTrue(g.session.execute('end_turn').success)
        self.assertTrue(g.session.execute('draw_cards', count=2).success)
        self.assertEqual(g.session.execute('draw_card').code, 'draw_limit_exceeded')
        before = copy.deepcopy(g.capture_undo_state())
        self.assertTrue(g.session.execute('end_turn').success)
        self.assertEqual(build_session_status(g).turn_draw_remaining, 4)
        self.assertTrue(g.session.undo())
        self.assertEqual(g.capture_undo_state(), before)
        self.assertEqual(build_session_status(g).turn_draw_remaining, 0)
        self.assertTrue(g.session.execute('end_turn', next_player=2).success)
        self.assertTrue(g.session.execute('draw_cards', count=4).success)
        self.assertEqual(g.session.execute('draw_card').code, 'draw_limit_exceeded')

    def test_all_sources_share_the_effective_override_and_refusal_is_atomic(self):
        g = self.game(individual_draw_limits=[2, None, 4]);g.discard_pile[:] = ['DISCARD']
        self.assertTrue(g.session.execute('draw_from_discard', source_index=0).success)
        preview = g.session.execute('search_draw_pile').value
        self.assertTrue(g.session.execute('take_searched_card', preview_token=preview.token, card_index=0).success)
        before = copy.deepcopy(g.capture_undo_state())
        for action, parameters in [('draw_card', {}), ('draw_cards', {'count': 2}),
                                   ('draw_from_discard', {'source_index': 0})]:
            self.assertEqual(g.session.execute(action, **parameters).code, 'draw_limit_exceeded')
            self.assertEqual(g.capture_undo_state(), before)
        self.assertTrue(g.session.undo())
        self.assertEqual(build_session_status(g).turn_draw_remaining, 1)

    def test_parent_and_override_switches_and_public_rules(self):
        g = self.game(enable_individual_draw_limits=False)
        self.assertEqual([effective_turn_draw_limit(g, i) for i in range(3)], [2, 2, 2])
        g.enable_individual_draw_limits = True;g.enable_turn_draw_limit = False
        self.assertIsNone(effective_turn_draw_limit(g))
        self.assertTrue(g.session.execute('draw_cards', count=5).success)
        g.enable_turn_draw_limit = True
        rules = format_rules_overview(build_rules_overview(g))
        self.assertIn('Individual draw limits', rules)
        self.assertNotIn('SECRET', rules)
        self.assertEqual(build_session_status(g).turn_draw_limit, 0)

    def test_validation_rejects_bad_types_counts_and_negative_limits(self):
        for limits in [None, {}, [False, None, 2], [-1, None, 2], [0, '2', 4], [0, 1.5, 4], [0, None]]:
            with self.subTest(limits=limits):
                with self.assertRaises(ValueError): self.game(individual_draw_limits=limits)
                with self.assertRaises(ValueError): validate_settings(dict(num_players=3,
                    enable_individual_draw_limits=True, individual_draw_limits=limits))
        for enabled in [1, 'true', None]:
            with self.assertRaises(ValueError): self.game(enable_individual_draw_limits=enabled)

    def test_save_legacy_restart_new_deal_and_presets(self):
        g = self.game(allow_new_deal=True);g.session.execute('end_turn');g.session.execute('draw_card')
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'save.json';save_session(g, path)
            loaded = load_session(Game, path)
            self.assertEqual(build_session_status(loaded).turn_draw_remaining, 1)
            self.assertEqual(loaded.restart().individual_draw_limits, [0, None, 4])
            self.assertTrue(loaded.session.execute('new_deal').success)
            self.assertEqual(loaded.individual_draw_limits, [0, None, 4])
            data = json.loads(path.read_text(encoding='utf-8'))
            data.pop('enable_individual_draw_limits');data.pop('individual_draw_limits')
            path.write_text(json.dumps(data), encoding='utf-8')
            self.assertFalse(load_session(Game, path).enable_individual_draw_limits)
            data['enable_individual_draw_limits'] = True;data['individual_draw_limits'] = [0, -1, 4]
            path.write_text(json.dumps(data), encoding='utf-8')
            with self.assertRaises(ValueError): load_session(Game, path)
            settings = dict(num_players=3, enable_turn_draw_limit=True, turn_draw_limit=2,
                            enable_individual_draw_limits=True, individual_draw_limits=[0, None, 4])
            preset = Path(folder) / 'preset.json'
            self.assertEqual(load_preset(preset, save_preset(preset, settings)).settings['individual_draw_limits'], [0, None, 4])
        self.assertEqual(configuration_values({'num_players': 3, 'individual_draw_limits': [None]*3}),
                         configuration_values({'num_players': 3}))

    def test_cli_flags_default_inheritance_and_invalid_overrides(self):
        args = ['--players', '3', '--hand', '0', '--turn-draw-limit', '2', '--player-draw-limit', '1', '0',
                '--player-draw-limit', '3', '4', '--json']
        with patch('portable_deck.cli.run_cli', return_value=0) as run: main(args)
        self.assertEqual(run.call_args.args[0].individual_draw_limits, [0, None, 4])
        with patch('portable_deck.cli.run_cli', return_value=0) as run:
            main(['--players', '2', '--player-draw-limit', '1', '0'])
        self.assertTrue(run.call_args.args[0].enable_turn_draw_limit)
        self.assertEqual(effective_turn_draw_limit(run.call_args.args[0], 1), 1)
        for extra in [['1', '-1'], ['4', '2'], ['1', '2', '--player-draw-limit', '1', '3'], ['0', '2']]:
            with patch('sys.stderr', new_callable=io.StringIO):
                with self.assertRaises(SystemExit): main(['--players', '3', '--player-draw-limit'] + extra)
        script = f"import sys;from portable_deck.cli import main;main({args!r});assert 'tkinter' not in sys.modules"
        result = subprocess.run([sys.executable, '-B', '-c', script],
            input='draw\nend\ndraw\nshow\nquit\n', text=True, capture_output=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        lines = [json.loads(line) for line in result.stdout.splitlines()]
        self.assertTrue(any(line.get('code') == 'draw_limit_exceeded' for line in lines))
        status = next(line['view']['status'] for line in lines if line['type'] == 'view')
        self.assertEqual((status['turn_draw_limit'], status['turn_draw_remaining']), (2, 1))
