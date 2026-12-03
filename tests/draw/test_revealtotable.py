import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tests.turns import test_turndrawlimit
from portable_deck.core.game import Game
from portable_deck.core.revealtotable import reveal_to_table
from portable_deck.core.actionerrors import ActionValidationError
from portable_deck.core.actionavailability import action_availability
from portable_deck.core.settingsvalidation import validate_settings
from portable_deck.core.rulesoverview import build_rules_overview, format_rules_overview
from portable_deck.app.sessionstorage import save_session, load_session
from portable_deck.app.settingspresets import save_preset, load_preset
from portable_deck.cli import main


class RevealToTableTests(unittest.TestCase):
    def game(self, **options):
        options.setdefault('allow_reveal_to_table',True)
        return test_turndrawlimit.TurnDrawLimitTests().game(**options)

    def test_public_top_card_direct_to_table_one_undo_checkpoint(self):
        g=self.game();g.players[0].hand[:]=['HAND']
        before=copy.deepcopy(g.capture_undo_state())
        result=g.session.execute('reveal_to_table')
        self.assertTrue(result.success);self.assertEqual(result.value,'SECRET_0')
        self.assertEqual(g.players[0].hand,['HAND'])
        self.assertEqual(g.table_cards,[dict(card='SECRET_0',player='Player1',face_up=True,position=[0,0])])
        self.assertEqual((g.cards_drawn_this_turn,g.cards_played_this_turn),(0,0))
        self.assertIn('SECRET_0',repr(result.events)+repr(result.messages))
        self.assertEqual(len(g.undo_stack),1);g.session.checkpoint_callback.assert_called_once()
        self.assertTrue(g.session.undo());self.assertEqual(g.capture_undo_state(),before)

    def test_named_pile_access_and_repeat_default_placement(self):
        g=self.game();g.draw_piles.add('mine','Mine',['A','B'],owner=0)
        g.draw_piles.add('other','Other',['X'],owner=1)
        self.assertEqual(g.session.execute('reveal_to_table',draw_pile_id='other').code,'access_denied')
        self.assertTrue(g.session.execute('reveal_to_table',draw_pile_id='mine').success)
        self.assertTrue(g.session.execute('reveal_to_table',draw_pile_id='mine').success)
        self.assertEqual([entry['position'] for entry in g.table_cards],[[0,0],[0,1]])
        self.assertEqual([entry['card'] for entry in g.table_cards],['A','B'])
        self.assertEqual(len(g.deck.flat_deck),12)
        self.assertEqual(g.session.execute('reveal_to_table',draw_pile_id='mine').code,'empty_deck')

    def test_full_table_invalid_target_flags_and_empty_source_do_not_draw(self):
        g=self.game(enable_table_limits=True,max_table_rows=1,max_table_columns=1)
        self.assertTrue(g.session.execute('reveal_to_table').success)
        before=copy.deepcopy(g.capture_undo_state())
        with patch.object(g.deck,'draw_card',wraps=g.deck.draw_card) as draw:
            self.assertEqual(g.session.execute('reveal_to_table').code,'table_full')
            with self.assertRaises(ActionValidationError):reveal_to_table(g)
            draw.assert_not_called()
        self.assertEqual(g.capture_undo_state(),before)
        g=self.game();before=copy.deepcopy(g.capture_undo_state())
        for position in [(99,99),(True,0),'bad',[0]]:
            self.assertEqual(g.session.execute('reveal_to_table',target_position=position).code,'invalid_target')
            self.assertEqual(g.capture_undo_state(),before)
        for options in [dict(allow_reveal_to_table=False),dict(enable_special_actions=False),dict(enable_table=False)]:
            self.assertEqual(self.game(**options).session.execute('reveal_to_table').code,'action_disabled')
        g=self.game();g.deck.flat_deck.clear()
        self.assertEqual(g.session.execute('reveal_to_table').code,'empty_deck')

    def test_no_individual_turn_limits_or_phase_consumed(self):
        g=self.game(turn_draw_limit=0,enable_turn_play_limit=True,turn_play_limit=0,
                    block_draw_after_play=True,enable_turn_draw_minimum=True,turn_draw_minimum=0)
        self.assertTrue(g.session.execute('reveal_to_table').success)
        self.assertEqual((g.cards_drawn_this_turn,g.cards_played_this_turn),(0,0))
        g=self.game(enable_turn_draw_minimum=True,turn_draw_minimum=2,require_draw_minimum_before_play=True)
        self.assertTrue(g.session.execute('reveal_to_table').success)
        self.assertEqual(g.session.execute('end_turn').code,'draw_minimum_not_met')
        g=self.game(block_draw_after_play=True);g.players[0].hand[:]=['HAND']
        self.assertTrue(g.session.execute('play_card',card_index=0).success)
        self.assertTrue(g.session.execute('reveal_to_table').success)

    def test_no_automatic_refill_and_failed_logging_rolls_back(self):
        g=self.game(enable_linked_recycling=True,allow_recycle_discard_to_deck=True,
                    draw_pile_recycling={'main':dict(personal=False,pile_index=0,automatic=True)})
        g.deck.flat_deck.clear();g.discard_pile[:]=['RECYCLE']
        before=copy.deepcopy(g.capture_undo_state())
        with patch.object(g,'recycle_discard_into_deck',side_effect=AssertionError('must not recycle')):
            self.assertEqual(g.session.execute('reveal_to_table').code,'empty_deck')
        self.assertEqual(g.capture_undo_state(),before)
        g=self.game();before=copy.deepcopy(g.capture_undo_state())
        with patch.object(g,'log_action',side_effect=ValueError('event failed')):
            self.assertFalse(g.session.execute('reveal_to_table').success)
        self.assertEqual(g.capture_undo_state(),before);self.assertFalse(g.undo_stack)

    def test_front_of_player_and_positioned_table_use_existing_positions(self):
        for options in [dict(allow_play_in_front_of_players=True),dict(allow_positioned_play=True)]:
            g=self.game(**options)
            self.assertTrue(g.session.execute('reveal_to_table').success)
            position=next(iter(g.available_table_positions()))
            self.assertTrue(g.session.execute('reveal_to_table',target_position=position).success)
            self.assertEqual(g.table_cards[-1]['position'],list(position))

    def test_save_legacy_restart_newdeal_presets_and_validation(self):
        g=self.game(allow_new_deal=True);g.session.execute('reveal_to_table')
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'save.json';save_session(g,path)
            loaded=load_session(Game,path);self.assertTrue(loaded.allow_reveal_to_table)
            self.assertEqual(loaded.table_cards[0]['card'],'SECRET_0')
            self.assertTrue(loaded.session.undo());self.assertFalse(loaded.table_cards)
            self.assertTrue(loaded.restart().allow_reveal_to_table)
            self.assertTrue(loaded.session.execute('new_deal').success);self.assertTrue(loaded.allow_reveal_to_table)
            original=json.loads(path.read_text(encoding='utf-8'))
            data=copy.deepcopy(original);data.pop('allow_reveal_to_table')
            path.write_text(json.dumps(data),encoding='utf-8')
            self.assertFalse(load_session(Game,path).allow_reveal_to_table)
            for value in [1,'true',None]:
                with self.assertRaises(ValueError):self.game(allow_reveal_to_table=value)
                with self.assertRaises(ValueError):validate_settings({'allow_reveal_to_table':value})
                data=copy.deepcopy(original);data['allow_reveal_to_table']=value
                path.write_text(json.dumps(data),encoding='utf-8')
                with self.assertRaises(ValueError):load_session(Game,path)
            preset=Path(folder)/'preset.json';settings=dict(num_players=3,enable_special_actions=True,allow_reveal_to_table=True)
            self.assertTrue(load_preset(preset,save_preset(preset,settings)).settings['allow_reveal_to_table'])
        self.assertIn('Reveal top draw card onto the table',format_rules_overview(build_rules_overview(g)))

    def test_cli_headless_flag_and_reveal(self):
        args=['--players','2','--hand','0','--reveal-to-table','--json']
        with patch('portable_deck.cli.run_cli',return_value=0) as run:main(args)
        self.assertTrue(run.call_args.args[0].allow_reveal_to_table)
        script=f"import sys;from portable_deck.cli import main;main({args!r});assert 'tkinter' not in sys.modules"
        result=subprocess.run([sys.executable,'-B','-c',script],input='reveal-table\nshow\nundo\nquit\n',
                              text=True,capture_output=True,timeout=30)
        self.assertEqual(result.returncode,0,result.stderr)
        lines=[json.loads(line) for line in result.stdout.splitlines()]
        self.assertTrue(any(line.get('action')=='reveal_to_table' and line['success'] for line in lines))
        status=next(line['view']['status'] for line in lines if line['type']=='view')
        self.assertEqual(status['table_count'],1)
        self.assertEqual([p['card_count'] for p in status['players']],[0,0])
