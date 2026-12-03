import copy
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tests.turns import test_turnplaylimit
from portable_deck.core.game import Game
from portable_deck.core.actionerrors import ActionValidationError
from portable_deck.core.actionavailability import drop_availability
from portable_deck.core.sessionstatus import build_session_status
from portable_deck.core.settingsvalidation import validate_settings
from portable_deck.core.rulesoverview import build_rules_overview, format_rules_overview
from portable_deck.app.sessionstorage import save_session, load_session
from portable_deck.app.settingspresets import save_preset, load_preset
from portable_deck.cli import main


class DrawBeforePlayTests(unittest.TestCase):
    def game(self, **options):
        defaults=dict(require_draw_minimum_before_play=True,enable_turn_draw_minimum=True,turn_draw_minimum=2)
        defaults.update(options)
        return test_turnplaylimit.TurnPlayLimitTests().game(**defaults)

    def test_all_play_actions_refuse_atomically_before_minimum(self):
        g=self.game(enable_personal_piles=True,allow_positioned_play=True,occupied_slot_action='swap',
                    enable_flipping=True,allow_face_down_table_cards=True)
        g.table_cards[:]=[dict(card='TABLE',player='P',position=[0,0],face_up=True)]
        before=copy.deepcopy(g.capture_undo_state())
        actions=[('play_card',dict(card_index=0)),('play_cards',dict(card_indices=[0,1])),
                 ('play_at_position',dict(card_index=0,target_position=(0,1))),
                 ('play_face_down',dict(card_index=0,target_position=(0,1))),
                 ('play_personal_pile',dict(card_index=0,owner=0,pile_index=0)),
                 ('swap_table_card',dict(card_index=0,table_index=0))]
        for action,parameters in actions:
            with self.subTest(action=action):
                result=g.session.execute(action,**parameters)
                self.assertEqual(result.code,'draw_before_play_required')
                self.assertNotIn('SECRET',repr(result))
                self.assertEqual(g.capture_undo_state(),before)
        for operation in [lambda:g.play_to_table(1,(0,1)),lambda:g.play_to_personal_pile(1,0,0),
                          lambda:g.swap_with_table(1,0)]:
            with self.assertRaises(ActionValidationError):operation()
        g.session.checkpoint_callback.assert_not_called();self.assertFalse(g.undo_stack)

    def test_counted_sources_unlock_play_and_undo_relocks_it(self):
        g=self.game(allow_draw_from_discard=True);g.discard_pile[:]=['DISCARD']
        self.assertEqual(drop_availability(g,'hand',0).availability.code,'draw_before_play_required')
        self.assertTrue(g.session.execute('draw_from_discard',source_index=0).success)
        self.assertEqual(g.session.execute('play_card',card_index=0).code,'draw_before_play_required')
        g.draw_piles.add('reserve','Reserve',['PRIVATE'])
        preview=g.session.execute('search_draw_pile',draw_pile_id='reserve').value
        self.assertTrue(g.session.execute('take_searched_card',preview_token=preview.token,
                                          card_index=0,draw_pile_id='reserve').success)
        self.assertTrue(drop_availability(g,'hand',0).availability.allowed)
        self.assertTrue(g.session.execute('play_card',card_index=0).success)
        self.assertTrue(g.session.undo());self.assertTrue(g.session.undo())
        self.assertEqual(drop_availability(g,'hand',0).availability.code,'draw_before_play_required')

    def test_individual_zero_and_disabled_switches(self):
        for options in [dict(require_draw_minimum_before_play=False),dict(enable_turn_draw_minimum=False),
                        dict(turn_draw_minimum=0)]:
            g=self.game(**options)
            self.assertTrue(g.session.execute('play_card',card_index=0).success)
        g=self.game(enable_individual_draw_minimums=True,individual_draw_minimums=[0,None,3])
        self.assertTrue(g.session.execute('play_card',card_index=0).success)
        self.assertTrue(g.session.execute('end_turn').success)
        g.players[1].hand[:]=['A','B']
        self.assertEqual(g.session.execute('play_card',card_index=0).code,'draw_before_play_required')
        self.assertEqual(build_session_status(g).turn_draw_missing,2)

    def test_waiver_honors_all_sources_and_reapplies_if_supply_returns(self):
        g=self.game(waive_draw_minimum_when_empty=True);g.deck.flat_deck.clear()
        self.assertTrue(g.session.execute('play_card',card_index=0).success)
        g.draw_piles.add('other','Other',['PRIVATE'],owner=1)
        self.assertTrue(drop_availability(g,'hand',0).availability.allowed)
        g.draw_piles.add('mine','Mine',['AVAILABLE'],owner=0)
        before=copy.deepcopy(g.capture_undo_state())
        self.assertEqual(g.session.execute('play_card',card_index=0).code,'draw_before_play_required')
        self.assertEqual(g.capture_undo_state(),before)
        g=self.game(waive_draw_minimum_when_empty=False);g.deck.flat_deck.clear()
        self.assertEqual(g.session.execute('play_card',card_index=0).code,'draw_before_play_required')

    def test_independent_play_limit_and_turn_reset(self):
        g=self.game(enable_turn_play_limit=False)
        self.assertEqual(g.session.execute('play_card',card_index=0).code,'draw_before_play_required')
        self.assertTrue(g.session.execute('draw_cards',count=2).success)
        self.assertTrue(g.session.execute('play_cards',card_indices=[0,1,2]).success)
        g=self.game(turn_play_limit=0)
        self.assertTrue(g.session.execute('draw_cards',count=2).success)
        self.assertEqual(g.session.execute('play_card',card_index=0).code,'play_limit_exceeded')
        g=self.game();g.session.execute('draw_cards',count=2)
        self.assertTrue(g.session.execute('end_turn',next_player=0).success)
        self.assertEqual(g.session.execute('play_card',card_index=0).code,'draw_before_play_required')
        self.assertTrue(g.session.undo())
        self.assertTrue(drop_availability(g,'hand',0).availability.allowed)

    def test_discard_and_fallback_behavior(self):
        g=self.game()
        self.assertTrue(g.session.execute('discard_card',card_index=0).success)
        self.assertEqual(g.cards_played_this_turn,0)
        g=self.game(enable_table=False,enable_discard_pile=False,enable_interactions=False)
        before=copy.deepcopy(g.capture_undo_state())
        self.assertEqual(g.session.execute('play_card',card_index=0).code,'draw_before_play_required')
        with self.assertRaises(ActionValidationError):g.play_back_to_draw_pile(1)
        self.assertEqual(g.capture_undo_state(),before)
        self.assertTrue(g.session.execute('draw_cards',count=2).success)
        self.assertTrue(g.session.execute('play_card',card_index=0).success)

    def test_save_legacy_restart_presets_and_validation(self):
        g=self.game(allow_new_deal=True);g.session.execute('draw_card')
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'save.json';save_session(g,path)
            loaded=load_session(Game,path)
            self.assertTrue(loaded.require_draw_minimum_before_play)
            self.assertEqual(loaded.session.execute('play_card',card_index=0).code,'draw_before_play_required')
            self.assertTrue(loaded.restart().require_draw_minimum_before_play)
            self.assertTrue(loaded.session.execute('new_deal').success)
            self.assertTrue(loaded.require_draw_minimum_before_play)
            original=json.loads(path.read_text(encoding='utf-8'))
            data=copy.deepcopy(original);data.pop('require_draw_minimum_before_play')
            path.write_text(json.dumps(data),encoding='utf-8')
            self.assertFalse(load_session(Game,path).require_draw_minimum_before_play)
            for value in [1,'true',None]:
                with self.assertRaises(ValueError):self.game(require_draw_minimum_before_play=value)
                with self.assertRaises(ValueError):validate_settings({'require_draw_minimum_before_play':value})
                data=copy.deepcopy(original);data['require_draw_minimum_before_play']=value
                path.write_text(json.dumps(data),encoding='utf-8')
                with self.assertRaises(ValueError):load_session(Game,path)
            settings=dict(num_players=3,enable_turn_draw_minimum=True,turn_draw_minimum=2,
                          require_draw_minimum_before_play=True)
            preset=Path(folder)/'preset.json'
            self.assertTrue(load_preset(preset,save_preset(preset,settings)).settings['require_draw_minimum_before_play'])
        self.assertTrue(build_session_status(g).require_draw_minimum_before_play)
        self.assertIn('Meet turn draw minimum before playing cards',format_rules_overview(build_rules_overview(g)))

    def test_cli_headless_flag_and_ordering(self):
        args=['--players','2','--hand','2','--turn-draw-minimum','1','--draw-minimum-before-play','--json']
        with patch('portable_deck.cli.run_cli',return_value=0) as run:main(args)
        self.assertTrue(run.call_args.args[0].require_draw_minimum_before_play)
        script=f"import sys;from portable_deck.cli import main;main({args!r});assert 'tkinter' not in sys.modules"
        result=subprocess.run([sys.executable,'-B','-c',script],input='play 1\ndraw\nplay 1\nshow\nend\nplay 1\nquit\n',
                              text=True,capture_output=True,timeout=30)
        self.assertEqual(result.returncode,0,result.stderr)
        lines=[json.loads(line) for line in result.stdout.splitlines()]
        self.assertEqual(sum(line.get('code')=='draw_before_play_required' for line in lines),2)
        self.assertTrue(any(line.get('action')=='play_card' and line['success'] for line in lines))
