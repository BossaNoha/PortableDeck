import copy
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tests.draw import test_linkedrecycling as linked_fixture
from portable_deck.core.game import Game
from portable_deck.core.actionavailability import ActionContext,action_availability
from portable_deck.core.drawrecycling import draw_capacity
from portable_deck.core.rulesoverview import build_rules_overview,format_rules_overview
from portable_deck.core.settingsvalidation import validate_settings
from portable_deck.app.sessionstorage import save_session,load_session
from portable_deck.app.settingspresets import save_preset,load_preset
from portable_deck.cli import main


class KeepTopRecyclingTests(unittest.TestCase):
    def game(self, target='mine', personal=True, automatic=False, keep_top=True):
        game=linked_fixture.LinkedRecyclingTests().game({target:dict(personal=personal,pile_index=1,
                                                     automatic=automatic,keep_top=keep_top)})
        game.draw_piles.get(target).cards.clear()
        game.enable_special_actions=True;game.allow_draw_multiple_cards=True
        return game

    def test_manual_recycling_keeps_top_and_only_moves_assigned_cards(self):
        for target,personal in (('main',False),('mine',False),('mine',True)):
            game=self.game(target,personal)
            source=game.personal_discard_piles[0][1] if personal else game.discard_piles[1]
            source[:]=['MOVE_A','MOVE_B','TOP']
            before=copy.deepcopy(game.capture_undo_state())
            with patch('portable_deck.core.gametable.random.shuffle',side_effect=lambda cards:cards.reverse()):
                result=game.session.execute('recycle_discard',draw_pile_id=target)
            self.assertTrue(result.success)
            self.assertEqual(result.value,2)
            self.assertEqual(source,['TOP'])
            self.assertEqual(game.draw_piles.get(target).cards,['MOVE_B','MOVE_A'])
            self.assertEqual(game.history[-1]['count'],2)
            self.assertNotIn('MOVE_A',repr(result.events)+repr(result.messages))
            game.session.checkpoint_callback.assert_called_once_with(game)
            self.assertTrue(game.session.undo())
            self.assertEqual(game.capture_undo_state(),before)

    def test_empty_or_top_only_cannot_be_recycled_or_automatically_drawn(self):
        for cards in ([],['TOP']):
            game=self.game(automatic=True)
            game.personal_discard_piles[0][1][:]=cards
            before=game.capture_undo_state()
            self.assertEqual(draw_capacity(game,'mine'),0)
            context=ActionContext(draw_pile_id='mine')
            self.assertFalse(action_availability(game,'recycle_discard',context).allowed)
            self.assertFalse(action_availability(game,'draw_card',context).allowed)
            with patch('portable_deck.core.gametable.random.shuffle') as shuffle:
                self.assertEqual(game.session.execute('recycle_discard',draw_pile_id='mine').code,'empty_discard')
                self.assertEqual(game.session.execute('draw_card',draw_pile_id='mine').code,'empty_deck')
                self.assertIsNone(game.deal_card_to_current('mine'))
            shuffle.assert_not_called()
            self.assertEqual(game.capture_undo_state(),before)
            game.session.checkpoint_callback.assert_not_called()

    def test_auto_refill_mid_batch_keeps_top_and_is_one_undo(self):
        game=self.game(automatic=True)
        game.draw_piles.get('mine').cards[:]=['FIRST','SECOND']
        game.personal_discard_piles[0][1][:]=['A','B','TOP']
        before=copy.deepcopy(game.capture_undo_state())
        self.assertEqual(draw_capacity(game,'mine'),4)
        with patch('portable_deck.core.gametable.random.shuffle'):
            result=game.session.execute('draw_cards',count=4,draw_pile_id='mine')
        self.assertTrue(result.success)
        self.assertEqual(game.players[0].hand,['FIRST','SECOND','A','B'])
        self.assertEqual(game.personal_discard_piles[0][1],['TOP'])
        self.assertEqual(len(game.undo_stack),1)
        game.session.checkpoint_callback.assert_called_once_with(game)
        self.assertTrue(game.session.undo())
        self.assertEqual(game.capture_undo_state(),before)

    def test_batch_cannot_spend_retained_card_and_rolls_back_shuffle_failure(self):
        for failure in ('capacity','shuffle'):
            game=self.game(automatic=True)
            game.draw_piles.get('mine').cards[:]=['FIRST']
            game.personal_discard_piles[0][1][:]=['A','B','TOP']
            before=copy.deepcopy(game.capture_undo_state())
            with patch('portable_deck.core.gametable.random.shuffle',side_effect=ValueError('Failed')) as shuffle:
                result=game.session.execute('draw_cards',count=4 if failure=='capacity' else 3,draw_pile_id='mine')
            self.assertFalse(result.success)
            if failure=='capacity': shuffle.assert_not_called()
            self.assertEqual(game.capture_undo_state(),before)
            self.assertFalse(game.undo_stack)
            game.session.checkpoint_callback.assert_not_called()

    def test_false_or_legacy_mode_moves_all_cards_and_preserves_old_capacity(self):
        game=self.game(automatic=True,keep_top=False)
        self.assertEqual(draw_capacity(game,'mine'),2)
        self.assertTrue(game.session.execute('recycle_discard',draw_pile_id='mine').success)
        self.assertEqual(game.personal_discard_piles[0][1],[])
        game=self.game(target='main',personal=False,automatic=True)
        game.enable_linked_recycling=False
        total=sum(len(cards) for _,cards in game.all_discard_piles())
        self.assertTrue(game.session.execute('recycle_discard').success)
        self.assertEqual(len(game.deck.flat_deck),total)
        self.assertFalse(any(cards for _,cards in game.all_discard_piles()))

    def test_parent_switches_and_ownership_still_apply(self):
        for change in ('automatic','manual','discard','owner'):
            game=self.game(automatic=True)
            if change=='automatic': game.draw_pile_recycling['mine']['automatic']=False
            elif change=='manual': game.allow_recycle_discard_to_deck=False
            elif change=='discard': game.enable_discard_pile=False
            else: game.current_player_index=1
            before=game.capture_undo_state()
            self.assertFalse(game.session.execute('draw_card',draw_pile_id='mine').success)
            self.assertEqual(game.capture_undo_state(),before)

    def test_same_discard_linked_twice_never_recycles_the_retained_top(self):
        game=self.game(target='main',personal=False)
        game.draw_pile_recycling['mine']=dict(personal=False,pile_index=1,keep_top=True)
        self.assertTrue(game.session.execute('recycle_discard').success)
        self.assertEqual(game.discard_piles[1],['SHARED_C'])
        self.assertFalse(game.session.execute('recycle_discard',draw_pile_id='mine').success)
        self.assertEqual(game.discard_piles[1],['SHARED_C'])

    def test_duplicate_card_labels_retain_one_copy_not_all_matching_cards(self):
        game=self.game()
        game.personal_discard_piles[0][1][:]=['SAME','SAME','SAME']
        result=game.session.execute('recycle_discard',draw_pile_id='mine')
        self.assertEqual(result.value,2)
        self.assertEqual(game.draw_piles.get('mine').cards,['SAME','SAME'])
        self.assertEqual(game.personal_discard_piles[0][1],['SAME'])

    def test_save_undo_restart_preset_and_strict_optional_fields(self):
        game=self.game()
        game.session.execute('recycle_discard',draw_pile_id='mine')
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'game.json';save_session(game,path);loaded=load_session(Game,path)
            self.assertEqual(loaded.personal_discard_piles[0][1],['OWN_B'])
            self.assertTrue(loaded.draw_pile_recycling['mine']['keep_top'])
            self.assertTrue(loaded.session.undo())
            self.assertEqual(loaded.personal_discard_piles[0][1],['OWN_A','OWN_B'])
            self.assertTrue(loaded.restart().draw_pile_recycling['mine']['keep_top'])
            values=dict(num_players=2,draw_pile_setup=linked_fixture.LinkedRecyclingTests().setup_data(),
                        shared_discard_pile_count=2,personal_discard_pile_count=2,
                        enable_linked_recycling=True,draw_pile_recycling=game.draw_pile_recycling)
            path=Path(folder)/'preset.json';saved=save_preset(path,values)
            self.assertTrue(load_preset(path,saved).settings['draw_pile_recycling']['mine']['keep_top'])
        self.assertIn('keep top discard card',format_rules_overview(build_rules_overview(game)))
        for link in (dict(personal=True,pile_index=1,keep_top=1),
                     dict(personal=True,pile_index=1,keep_top=True,unknown=True)):
            with self.assertRaises(ValueError): validate_settings(dict(values,draw_pile_recycling={'mine':link}))

    def test_cli_flag_and_headless_end_to_end_recycle(self):
        args=['--players','2','--hand','0','--draw-pile','mine','Mine','1','0',
              '--recycle-from','mine','shared','1','--keep-top-discard','mine',
              '--initial-discard-pile','1','3','main','--json']
        with patch('portable_deck.cli.run_cli',return_value=0) as run: main(args)
        self.assertTrue(run.call_args.args[0].draw_pile_recycling['mine']['keep_top'])
        script=f"import sys;from portable_deck.cli import main;main({args!r});assert 'tkinter' not in sys.modules"
        result=subprocess.run([sys.executable,'-B','-c',script],input='source mine\nrecycle\nsources\nquit\n',
                              capture_output=True,text=True,timeout=30,cwd=Path(__file__).resolve().parents[2])
        self.assertEqual(result.returncode,0,result.stderr)
        records=[json.loads(line) for line in result.stdout.splitlines()]
        self.assertTrue(all(r['success'] for r in records if r['type']=='result'))
        piles=next(r['piles'] for r in records if r['type']=='draw_sources')
        self.assertEqual(next(p['card_count'] for p in piles if p['id']=='mine'),2)
        with patch('sys.stderr',new_callable=io.StringIO):
            with self.assertRaises(SystemExit): main(['--keep-top-discard','main'])
