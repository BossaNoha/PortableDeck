import copy
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tests.turns import test_turndrawminimum
from portable_deck.core.turndrawminimum import has_draw_supply, draw_minimum_waived
from portable_deck.core.sessionstatus import build_session_status
from portable_deck.core.rulesoverview import build_rules_overview, format_rules_overview
from portable_deck.core.settingsvalidation import validate_settings
from portable_deck.app.turnhandoff import TurnHandoffController
from portable_deck.app.sessionstorage import save_session, load_session
from portable_deck.app.settingspresets import save_preset, load_preset
from portable_deck.core.game import Game
from portable_deck.cli import main


class EmptyDrawWaiverTests(unittest.TestCase):
    def game(self, **options):
        options.setdefault('waive_draw_minimum_when_empty', True)
        g = test_turndrawminimum.TurnDrawMinimumTests().game(**options)
        g.deck.flat_deck.clear()
        return g

    def test_empty_sources_allow_all_turn_end_modes_and_undo(self):
        for parameters in [{}, dict(next_player=0), dict(next_player=2), dict(skip_next=True)]:
            g = self.game();before = copy.deepcopy(g.capture_undo_state())
            status = build_session_status(g)
            self.assertEqual(status.turn_draw_missing, 2)
            self.assertTrue(status.turn_draw_minimum_waived)
            self.assertTrue(g.session.end_turn_availability(**parameters).allowed)
            self.assertEqual(g.capture_undo_state(), before)
            self.assertTrue(g.session.execute('end_turn', **parameters).success)
            self.assertTrue(g.session.undo());self.assertEqual(g.capture_undo_state(), before)
        g = self.game();g.finish_turn();self.assertEqual(g.current_player_index, 1)

    def test_disabled_parent_disabled_and_zero_minimum(self):
        g = self.game(waive_draw_minimum_when_empty=False)
        self.assertFalse(draw_minimum_waived(g))
        self.assertEqual(g.session.execute('end_turn').code, 'draw_minimum_not_met')
        for options in [dict(enable_turn_draw_minimum=False), dict(turn_draw_minimum=0)]:
            g = self.game(**options)
            self.assertFalse(draw_minimum_waived(g));self.assertTrue(g.session.execute('end_turn').success)

    def test_all_accessible_draw_piles_count_but_other_players_sources_do_not(self):
        for owner in [None, 0, 1]:
            g = self.game();g.draw_piles.add('reserve', 'Reserve', ['PRIVATE'], owner=owner)
            before = copy.deepcopy(g.capture_undo_state())
            self.assertEqual(has_draw_supply(g), owner != 1)
            self.assertEqual(g.session.end_turn_availability().allowed, owner == 1)
            self.assertEqual(g.capture_undo_state(), before)
        g = self.game();g.deck.flat_deck[:] = ['LAST']
        self.assertFalse(draw_minimum_waived(g))
        self.assertTrue(g.session.execute('draw_card').success)
        self.assertTrue(draw_minimum_waived(g))
        self.assertTrue(g.session.undo());self.assertFalse(draw_minimum_waived(g))

    def test_discard_supply_counts_only_if_drawing_or_recycling_is_enabled(self):
        for direct, recycle in [(False, False), (True, False), (False, True)]:
            g = self.game(allow_draw_from_discard=direct, allow_recycle_discard_to_deck=recycle)
            g.discard_pile[:] = ['DISCARD']
            self.assertEqual(has_draw_supply(g), direct or recycle)
        g = self.game();g.personal_discard_piles[1].append(['PERSONAL'])
        self.assertTrue(has_draw_supply(g))
        self.assertFalse(draw_minimum_waived(g))

    def test_manual_automatic_recycling_and_retained_top_use_actual_capacity(self):
        for automatic in [False, True]:
            g = self.game(allow_draw_from_discard=False, enable_linked_recycling=True,
                allow_recycle_discard_to_deck=True,
                draw_pile_recycling={'main': dict(personal=False, pile_index=0, automatic=automatic, keep_top=True)})
            g.discard_pile[:] = ['TOP']
            self.assertTrue(draw_minimum_waived(g))
            g.discard_pile.insert(0, 'RECYCLE')
            before = copy.deepcopy(g.capture_undo_state())
            with patch.object(g, 'recycle_discard_into_deck', side_effect=AssertionError('query must not recycle')):
                self.assertFalse(draw_minimum_waived(g))
                self.assertFalse(g.session.end_turn_availability().allowed)
            self.assertEqual(g.capture_undo_state(), before)
        g = self.game(allow_draw_from_discard=False, enable_linked_recycling=True,
                      allow_recycle_discard_to_deck=True)
        g.discard_pile[:] = ['UNLINKED']
        self.assertTrue(draw_minimum_waived(g))

    def test_supply_restored_during_handoff_is_rechecked_before_commit(self):
        g = self.game();flow = TurnHandoffController(g.session, enabled=True)
        self.assertTrue(flow.request(lambda: g.session.execute('end_turn')).success)
        g.deck.flat_deck[:] = ['RETURNED']
        self.assertEqual(flow.confirm().code, 'draw_minimum_not_met')
        self.assertEqual(g.current_player_index, 0)
        self.assertTrue(flow.cancel().success)
        g.session.execute('draw_card')
        self.assertTrue(draw_minimum_waived(g))

    def test_waiver_does_not_override_other_turn_restrictions(self):
        g = self.game(enable_end_turn_hand_limit=True, end_turn_hand_limit=0)
        g.players[0].hand[:] = ['HAND']
        self.assertTrue(draw_minimum_waived(g))
        self.assertEqual(g.session.execute('end_turn').code, 'hand_limit_exceeded')
        self.assertFalse(g.session.execute('end_turn', next_player=99).success)
        g.players[0].hand.clear()
        self.assertTrue(g.session.execute('end_turn').success)

    def test_save_legacy_presets_restart_and_validation(self):
        g = self.game(allow_new_deal=True)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'save.json';save_session(g, path)
            loaded = load_session(Game, path)
            self.assertTrue(draw_minimum_waived(loaded))
            self.assertTrue(loaded.restart().waive_draw_minimum_when_empty)
            self.assertTrue(loaded.session.execute('new_deal').success)
            self.assertTrue(loaded.waive_draw_minimum_when_empty)
            original = json.loads(path.read_text(encoding='utf-8'))
            data = copy.deepcopy(original);data.pop('waive_draw_minimum_when_empty')
            path.write_text(json.dumps(data), encoding='utf-8')
            self.assertFalse(load_session(Game, path).waive_draw_minimum_when_empty)
            for value in [1, 'true', None]:
                with self.assertRaises(ValueError): self.game(waive_draw_minimum_when_empty=value)
                with self.assertRaises(ValueError): validate_settings({'waive_draw_minimum_when_empty': value})
                data = copy.deepcopy(original);data['waive_draw_minimum_when_empty'] = value
                path.write_text(json.dumps(data), encoding='utf-8')
                with self.assertRaises(ValueError): load_session(Game, path)
            settings = dict(num_players=3, enable_turn_draw_minimum=True, turn_draw_minimum=2,
                            waive_draw_minimum_when_empty=True)
            preset = Path(folder) / 'preset.json'
            self.assertTrue(load_preset(preset, save_preset(preset, settings)).settings['waive_draw_minimum_when_empty'])
        rules = format_rules_overview(build_rules_overview(g))
        self.assertIn('Waive draw minimum', rules)
        self.assertNotIn('PRIVATE', rules)

    def test_cli_flag_and_headless_exhausted_session(self):
        with patch('portable_deck.cli.run_cli', return_value=0) as run:
            main(['--turn-draw-minimum','2','--waive-draw-minimum-when-empty'])
        self.assertTrue(run.call_args.args[0].waive_draw_minimum_when_empty)
        g = self.game()
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'save.json';save_session(g, path)
            args = ['--load', str(path), '--json']
            script = f"import sys;from portable_deck.cli import main;main({args!r});assert 'tkinter' not in sys.modules"
            result = subprocess.run([sys.executable,'-B','-c',script], input='show\nend\nquit\n',
                                    text=True,capture_output=True,timeout=30)
        self.assertEqual(result.returncode,0,result.stderr)
        lines = [json.loads(line) for line in result.stdout.splitlines()]
        status = next(line['view']['status'] for line in lines if line['type']=='view')
        self.assertTrue(status['turn_draw_minimum_waived'])
        self.assertTrue(any(line.get('action')=='end_turn' and line['success'] for line in lines))
