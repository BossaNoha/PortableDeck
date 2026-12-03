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
from portable_deck.core.actionerrors import ActionValidationError
from portable_deck.core.sessionstatus import build_session_status
from portable_deck.core.settingsvalidation import validate_settings
from portable_deck.core.rulesoverview import build_rules_overview, format_rules_overview
from portable_deck.app.turnhandoff import TurnHandoffController
from portable_deck.app.sessionstorage import save_session, load_session
from portable_deck.app.settingspresets import save_preset, load_preset
from portable_deck.core.game import Game
from portable_deck.cli import main


class TurnDrawMinimumTests(unittest.TestCase):
    def game(self, **options):
        defaults = dict(enable_turn_draw_minimum=True, turn_draw_minimum=2, allow_draw_from_discard=True)
        defaults.update(options)
        return test_turndrawlimit.TurnDrawLimitTests().game(**defaults)

    def test_every_turn_end_rejects_without_mutation_and_direct_model_checks(self):
        for parameters in [{}, dict(next_player=0), dict(next_player=2), dict(skip_next=True)]:
            g = self.game();g.session.execute('draw_card')
            before = copy.deepcopy(g.capture_undo_state());stack = copy.deepcopy(g.undo_stack)
            result = g.session.execute('end_turn', **parameters)
            self.assertEqual(result.code, 'draw_minimum_not_met')
            self.assertIn('1 more', result.message)
            self.assertNotIn('SECRET', repr(result))
            self.assertEqual(g.capture_undo_state(), before);self.assertEqual(g.undo_stack, stack)
            self.assertFalse(g.session.end_turn_availability(**parameters).allowed)
            with self.assertRaises(ActionValidationError): g.finish_turn(**parameters)
            self.assertEqual(g.capture_undo_state(), before)
            self.assertTrue(g.session.execute('draw_card').success)
            self.assertTrue(g.session.execute('end_turn', **parameters).success)
            self.assertEqual(build_session_status(g).turn_draw_missing, 2)
            self.assertTrue(g.session.undo())
            self.assertEqual(build_session_status(g).turn_draw_missing, 0)

    def test_all_draw_sources_count_and_other_distribution_does_not(self):
        g = self.game(allow_deal_cards=True, enable_personal_piles=True, allow_take_personal_cards=True)
        g.personal_piles[0][0] = ['PILE'];g.discard_pile[:] = ['DISCARD']
        self.assertTrue(g.session.execute('deal_cards', count=1).success)
        self.assertTrue(g.session.execute('take_personal_cards', owner=0, pile_index=0, card_indices=[0]).success)
        self.assertEqual(build_session_status(g).turn_draw_missing, 2)
        self.assertTrue(g.session.execute('draw_from_discard', source_index=0).success)
        g.draw_piles.add('reserve', 'Reserve', ['RES_A'])
        preview = g.session.execute('search_draw_pile', draw_pile_id='reserve').value
        self.assertTrue(g.session.execute('take_searched_card', draw_pile_id='reserve',
                                          preview_token=preview.token, card_index=0).success)
        self.assertTrue(g.session.end_turn_availability().allowed)
        self.assertTrue(g.session.undo())
        self.assertEqual(build_session_status(g).turn_draw_missing, 1)

    def test_disabled_zero_no_maximum_and_empty_sources(self):
        for options in [dict(enable_turn_draw_minimum=False), dict(turn_draw_minimum=0)]:
            self.assertTrue(self.game(**options).session.execute('end_turn').success)
        g = self.game(enable_turn_draw_limit=False)
        self.assertTrue(g.session.execute('draw_cards', count=4).success)
        self.assertTrue(g.session.execute('end_turn').success)
        g = self.game();g.deck.flat_deck.clear()
        self.assertEqual(g.session.execute('end_turn').code, 'draw_minimum_not_met')
        self.assertEqual(build_session_status(g).turn_draw_missing, 2)

    def test_departure_is_not_blocked_by_minimum(self):
        g = self.game(enable_player_leaving=True)
        self.assertTrue(g.session.execute('leave_session').success)
        self.assertIn(0, g.left_players)
        self.assertEqual(g.current_player_index, 1)
        self.assertEqual(build_session_status(g).turn_draw_missing, 2)
        self.assertTrue(g.session.undo())
        self.assertEqual(g.left_players, [])
        self.assertEqual(g.session.execute('end_turn').code, 'draw_minimum_not_met')

    def test_validation_catches_types_and_conflicting_individual_bounds(self):
        for minimum in [-1, True, None, '2', 1.5]:
            with self.assertRaises(ValueError): self.game(turn_draw_minimum=minimum)
            with self.assertRaises(ValueError): validate_settings(dict(num_players=3, turn_draw_minimum=minimum))
        for enabled in [1, 'true', None]:
            with self.assertRaises(ValueError): self.game(enable_turn_draw_minimum=enabled)
        for overrides in [dict(turn_draw_limit=1), dict(enable_individual_draw_limits=True,
                                                      individual_draw_limits=[3, None, 0])]:
            with self.assertRaises(ValueError): self.game(**overrides)
        with self.assertRaises(ValueError): validate_settings(dict(num_players=3, enable_turn_draw_minimum=True,
            turn_draw_minimum=2, enable_turn_draw_limit=True, turn_draw_limit=1))
        self.assertTrue(self.game(turn_draw_limit=2).session.execute('draw_cards', count=2).success)

    def test_handoff_refuses_before_hiding_and_rechecks_when_ready(self):
        g = self.game();flow = TurnHandoffController(g.session, enabled=True)
        advance = lambda: g.session.execute('end_turn')
        self.assertEqual(flow.request(advance).code, 'draw_minimum_not_met');self.assertFalse(flow.pending)
        g.session.execute('draw_cards', count=2)
        self.assertTrue(flow.request(advance).success);self.assertTrue(flow.pending)
        self.assertTrue(g.session.undo())
        self.assertEqual(flow.confirm().code, 'draw_minimum_not_met')
        self.assertEqual(g.current_player_index, 0)
        self.assertTrue(flow.cancel().success)

    def test_save_undo_restart_newdeal_presets_and_legacy(self):
        g = self.game(allow_new_deal=True);g.session.execute('draw_card')
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'save.json';save_session(g, path)
            loaded = load_session(Game, path)
            self.assertEqual(build_session_status(loaded).turn_draw_missing, 1)
            self.assertEqual(loaded.session.execute('end_turn').code, 'draw_minimum_not_met')
            self.assertTrue(loaded.session.undo());self.assertEqual(build_session_status(loaded).turn_draw_missing, 2)
            restarted = loaded.restart()
            self.assertTrue(restarted.enable_turn_draw_minimum);self.assertEqual(restarted.turn_draw_minimum, 2)
            self.assertTrue(loaded.session.execute('new_deal').success)
            self.assertEqual(build_session_status(loaded).turn_draw_missing, 2)
            data = json.loads(path.read_text(encoding='utf-8'))
            data.pop('enable_turn_draw_minimum');data.pop('turn_draw_minimum')
            path.write_text(json.dumps(data), encoding='utf-8')
            self.assertFalse(load_session(Game, path).enable_turn_draw_minimum)
            data['enable_turn_draw_minimum'] = True;data['turn_draw_minimum'] = 4
            path.write_text(json.dumps(data), encoding='utf-8')
            with self.assertRaises(ValueError): load_session(Game, path)
            preset = Path(folder) / 'preset.json'
            settings = dict(num_players=3, enable_turn_draw_minimum=True, turn_draw_minimum=2)
            self.assertEqual(load_preset(preset, save_preset(preset, settings)).settings['turn_draw_minimum'], 2)
        rules = format_rules_overview(build_rules_overview(g))
        self.assertIn('Minimum cards drawn before ending turn: 2', rules);self.assertNotIn('SECRET', rules)

    def test_cli_headless_minimum_and_validation(self):
        args = ['--players', '2', '--hand', '0', '--turn-draw-minimum', '1', '--json']
        with patch('portable_deck.cli.run_cli', return_value=0) as run: main(args)
        self.assertTrue(run.call_args.args[0].enable_turn_draw_minimum)
        script = f"import sys;from portable_deck.cli import main;main({args!r});assert 'tkinter' not in sys.modules"
        result = subprocess.run([sys.executable, '-B', '-c', script],
            input='end\ndraw\nshow\nend\nend\nquit\n', text=True, capture_output=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        lines = [json.loads(line) for line in result.stdout.splitlines()]
        self.assertEqual(sum(line.get('code')=='draw_minimum_not_met' for line in lines), 2)
        status = next(line['view']['status'] for line in lines if line['type']=='view')
        self.assertEqual((status['turn_draw_minimum'], status['turn_draw_missing']), (1, 0))
        for options in [['--turn-draw-minimum','-1'], ['--turn-draw-minimum','2','--turn-draw-limit','1']]:
            with patch('sys.stderr', new_callable=io.StringIO):
                with self.assertRaises(SystemExit): main(options)
