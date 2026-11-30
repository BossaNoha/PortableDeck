import copy
import io
import json
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from unittest.mock import Mock,patch

from portable_deck.core.game import Game
from portable_deck.core.rulesoverview import build_rules_overview,format_rules_overview
from portable_deck.core.settingsvalidation import validate_settings
from portable_deck.app.sessionstorage import save_session,load_session
from portable_deck.app.settingspresets import save_preset,load_preset
from portable_deck.cli import CLIClient,main


class DrawPeekBottomTests(unittest.TestCase):
    def game(self, **options):
        game=Game(2,str(Path(__file__).resolve().parents[1]/'decks/demodeck.json'),enable_undo=True,
                  enable_special_actions=True,allow_peek_draw_pile=True,
                  allow_bottom_draw_peek=options.pop('allow_bottom_draw_peek',True),**options)
        game.start(0);game.deck.flat_deck=['PRIVATE_A','PRIVATE_B','PRIVATE_C','TAIL_D','TAIL_E']
        game.session.checkpoint_callback=Mock(return_value=None)
        return game

    def peek(self,game,count=2,source='main'):
        result=game.session.execute('peek_draw_pile',count=count,draw_pile_id=source)
        self.assertTrue(result.success);return result.value

    def bottom(self,game,view,order=None,source=None):
        return game.session.execute('bottom_draw_peek',preview_token=view.token,order=order,
                                    draw_pile_id=view.draw_pile_id if source is None else source)

    def test_bottom_only_preserves_original_order_with_one_undo(self):
        game=self.game();before=copy.deepcopy(game.capture_undo_state());view=self.peek(game)
        self.assertTrue(view.token);self.assertFalse(game.allow_reorder_draw_peek)
        with patch('portable_deck.core.drawpile.random.shuffle',side_effect=AssertionError('Shuffled')):
            result=self.bottom(game,view)
        self.assertTrue(result.success);self.assertEqual(result.value,2)
        self.assertEqual(game.deck.flat_deck,['PRIVATE_C','TAIL_D','TAIL_E','PRIVATE_A','PRIVATE_B'])
        self.assertNotIn('PRIVATE_',repr(result.events)+repr(result.messages))
        self.assertNotIn(view.token,repr(result.events)+repr(result.messages))
        self.assertEqual(game.players[0].hand,[]);self.assertEqual(game.cards_drawn_this_turn,0)
        self.assertEqual(len(game.undo_stack),1);game.session.checkpoint_callback.assert_called_once_with(game)
        self.assertTrue(game.session.undo());self.assertEqual(game.capture_undo_state(),before)
        self.assertEqual(self.bottom(game,view).code,'stale_preview')

    def test_permuting_bottom_group_requires_separate_reordering_permission(self):
        game=self.game();view=self.peek(game,count=3);before=game.capture_undo_state()
        self.assertEqual(self.bottom(game,view,[2,0,1]).code,'action_disabled')
        self.assertEqual(game.capture_undo_state(),before)
        self.assertTrue(self.bottom(game,view).success)
        game=self.game(allow_reorder_draw_peek=True);view=self.peek(game,count=3)
        self.assertTrue(self.bottom(game,view,[2,0,1]).success)
        self.assertEqual(game.deck.flat_deck,['TAIL_D','TAIL_E','PRIVATE_C','PRIVATE_A','PRIVATE_B'])

    def test_single_card_moves_to_bottom_and_whole_unchanged_deck_is_noop(self):
        game=self.game();view=self.peek(game,count=1)
        self.assertTrue(self.bottom(game,view).success)
        self.assertEqual(game.deck.flat_deck,['PRIVATE_B','PRIVATE_C','TAIL_D','TAIL_E','PRIVATE_A'])
        game=self.game();view=self.peek(game,count=5);before=game.capture_undo_state()
        self.assertEqual(self.bottom(game,view).code,'same_order')
        self.assertEqual(game.capture_undo_state(),before);self.assertFalse(game.undo_stack)
        game.session.checkpoint_callback.assert_not_called()
        game=self.game(allow_reorder_draw_peek=True);view=self.peek(game,count=5)
        self.assertTrue(self.bottom(game,view,[4,3,2,1,0]).success)
        self.assertEqual(game.deck.flat_deck,['TAIL_E','TAIL_D','PRIVATE_C','PRIVATE_B','PRIVATE_A'])

    def test_shared_owned_piles_and_wrong_source_or_viewer(self):
        for owner in (None,0):
            game=self.game();game.draw_piles.add('named','Named',['A','B','C','D'],owner=owner)
            view=self.peek(game,source='named');original=game.deck.flat_deck.copy()
            self.assertEqual(self.bottom(game,view,source='main').code,'stale_preview')
            self.assertTrue(self.bottom(game,view).success)
            self.assertEqual(game.draw_piles.get('named').cards,['C','D','A','B'])
            self.assertEqual(game.deck.flat_deck,original)
        game=self.game();view=self.peek(game);game.current_player_index=1
        self.assertEqual(self.bottom(game,view).code,'stale_preview')

    def test_stale_order_turn_and_invalid_permutations_never_apply(self):
        for failure in ('pile','turn','bad_order'):
            game=self.game();view=self.peek(game)
            if failure=='pile': game.deck.flat_deck[-1]='CHANGED'
            elif failure=='turn': game.session.execute('end_turn');game.session.execute('end_turn')
            before=game.capture_undo_state()
            self.assertFalse(self.bottom(game,view,[0,0] if failure=='bad_order' else None).success)
            self.assertEqual(game.capture_undo_state(),before)
        game=self.game();before=game.capture_undo_state()
        self.assertFalse(game.session.execute('bottom_draw_peek',preview_token='forged').success)
        self.assertEqual(game.capture_undo_state(),before)

    def test_disabled_parent_peek_or_bottom_permission_blocks(self):
        for field in ('enable_special_actions','allow_peek_draw_pile','allow_bottom_draw_peek'):
            game=self.game();view=self.peek(game);setattr(game,field,False)
            before=game.capture_undo_state()
            self.assertFalse(self.bottom(game,view).success)
            self.assertEqual(game.capture_undo_state(),before)
            game.session.checkpoint_callback.assert_not_called()

    def test_duplicate_labels_and_failure_rollback_preserve_every_card(self):
        game=self.game();game.deck.flat_deck=['SAME','SAME','OTHER','TAIL'];view=self.peek(game)
        before=Counter(game.deck.flat_deck)
        self.assertTrue(self.bottom(game,view).success)
        self.assertEqual(game.deck.flat_deck,['OTHER','TAIL','SAME','SAME'])
        self.assertEqual(Counter(game.deck.flat_deck),before)
        game=self.game();view=self.peek(game);before=game.capture_undo_state()
        with patch.object(game,'log_action',side_effect=ValueError('Failed')):
            self.assertFalse(self.bottom(game,view).success)
        self.assertEqual(game.capture_undo_state(),before)
        self.assertFalse(game.undo_stack);game.session.checkpoint_callback.assert_not_called()

    def test_save_undo_restart_and_legacy_permission(self):
        game=self.game();view=self.peek(game);self.bottom(game,view)
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'save.json';save_session(game,path);loaded=load_session(Game,path)
            self.assertTrue(loaded.allow_bottom_draw_peek)
            self.assertEqual(loaded.deck.flat_deck,game.deck.flat_deck)
            self.assertTrue(loaded.session.undo())
            self.assertEqual(loaded.deck.flat_deck,['PRIVATE_A','PRIVATE_B','PRIVATE_C','TAIL_D','TAIL_E'])
            self.assertTrue(loaded.restart().allow_bottom_draw_peek)
            data=json.loads(path.read_text(encoding='utf-8'));del data['allow_bottom_draw_peek']
            path.write_text(json.dumps(data),encoding='utf-8')
            self.assertFalse(load_session(Game,path).allow_bottom_draw_peek)

    def test_presets_rules_and_strict_flag_validation(self):
        values=dict(num_players=2,enable_special_actions=True,allow_peek_draw_pile=True,allow_bottom_draw_peek=True)
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'preset.json';saved=save_preset(path,values)
            self.assertTrue(load_preset(path,saved).settings['allow_bottom_draw_peek'])
        self.assertIn('Move privately peeked cards to the bottom',format_rules_overview(build_rules_overview(self.game())))
        with self.assertRaises(ValueError): self.game(allow_bottom_draw_peek=1)
        with self.assertRaises(ValueError): validate_settings(dict(values,allow_bottom_draw_peek=1))

    def test_cli_original_or_custom_order_and_headless_flags(self):
        for enabled,command,expected in ((False,'bottom-peek',['PRIVATE_C','TAIL_D','TAIL_E','PRIVATE_A','PRIVATE_B']),
                                         (True,'bottom-peek 2 1',['PRIVATE_C','TAIL_D','TAIL_E','PRIVATE_B','PRIVATE_A'])):
            game=self.game(allow_reorder_draw_peek=enabled);out=io.StringIO();client=CLIClient(game,out,structured=True)
            client.command('peek 2');client.command(command)
            self.assertEqual(game.deck.flat_deck,expected)
            public=[json.loads(line) for line in out.getvalue().splitlines() if json.loads(line)['type']=='result']
            self.assertNotIn('PRIVATE_',repr(public))
        args=['--players','2','--hand','0','--bottom-draw-peek','--json']
        with patch('portable_deck.cli.run_cli',return_value=0) as run: main(args)
        self.assertTrue(run.call_args.args[0].allow_bottom_draw_peek)
        self.assertTrue(run.call_args.args[0].allow_peek_draw_pile)
        self.assertFalse(run.call_args.args[0].allow_reorder_draw_peek)
        script=f"import sys;from portable_deck.cli import main;main({args!r});assert 'tkinter' not in sys.modules"
        result=subprocess.run([sys.executable,'-B','-c',script],input='peek 2\nbottom-peek\nundo\nquit\n',
                              text=True,capture_output=True,timeout=30,cwd=Path(__file__).resolve().parents[1])
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertTrue(all(json.loads(line)['success'] for line in result.stdout.splitlines() if json.loads(line)['type']=='result'))
