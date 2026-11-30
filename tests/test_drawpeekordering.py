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


class DrawPeekOrderingTests(unittest.TestCase):
    def game(self, **options):
        game=Game(2,str(Path(__file__).resolve().parents[1]/'decks/demodeck.json'),enable_undo=True,
                  enable_special_actions=options.pop('enable_special_actions',True),
                  allow_peek_draw_pile=options.pop('allow_peek_draw_pile',True),
                  allow_reorder_draw_peek=options.pop('allow_reorder_draw_peek',True))
        game.start(0);game.deck.flat_deck=['SECRET_A','SECRET_B','SECRET_C','TAIL_D','TAIL_E']
        game.session.checkpoint_callback=Mock(return_value=None)
        return game

    def peek(self,game,source='main',count=3):
        result=game.session.execute('peek_draw_pile',count=count,draw_pile_id=source)
        self.assertTrue(result.success)
        return result.value

    def apply(self,game,view,order,source=None):
        return game.session.execute('reorder_draw_peek',preview_token=view.token,order=order,
                                    draw_pile_id=view.draw_pile_id if source is None else source)

    def test_confirm_changes_only_prefix_with_private_log_one_undo_and_checkpoint(self):
        game=self.game();before=copy.deepcopy(game.capture_undo_state());view=self.peek(game)
        self.assertEqual(game.capture_undo_state(),before);self.assertTrue(view.token)
        result=self.apply(game,view,[2,0,1])
        self.assertTrue(result.success);self.assertEqual(result.value,3)
        self.assertEqual(game.deck.flat_deck,['SECRET_C','SECRET_A','SECRET_B','TAIL_D','TAIL_E'])
        self.assertNotIn('SECRET_',repr(result.events)+repr(result.messages))
        self.assertNotIn(view.token,repr(result.events)+repr(result.messages))
        self.assertNotIn('order',result.events[0])
        self.assertEqual(len(game.undo_stack),1);game.session.checkpoint_callback.assert_called_once_with(game)
        self.assertTrue(game.session.undo());self.assertEqual(game.capture_undo_state(),before)
        self.assertEqual(self.apply(game,view,[2,0,1]).code,'stale_preview')

    def test_shared_owned_piles_and_wrong_source_or_viewer(self):
        for owner in (None,0):
            game=self.game();game.draw_piles.add('named','Named',['A','B','C','TAIL'],owner=owner)
            view=self.peek(game,'named');main=game.deck.flat_deck.copy()
            self.assertEqual(self.apply(game,view,[2,0,1],source='main').code,'stale_preview')
            self.assertTrue(self.apply(game,view,[2,0,1]).success)
            self.assertEqual(game.draw_piles.get('named').cards,['C','A','B','TAIL'])
            self.assertEqual(game.deck.flat_deck,main)
        game=self.game();view=self.peek(game);game.current_player_index=1
        self.assertEqual(self.apply(game,view,[2,0,1]).code,'stale_preview')

    def test_invalid_permutations_and_noop_do_not_consume_valid_preview(self):
        for order in (None,'201',[2,0],[2,0,1,3],[2,0,0],[2,0,3],[True,0,2],[2.0,0,1],[[2],0,1],[0,1,2]):
            game=self.game();view=self.peek(game);before=game.capture_undo_state()
            self.assertFalse(self.apply(game,view,order).success)
            self.assertEqual(game.capture_undo_state(),before)
            game.session.checkpoint_callback.assert_not_called()
            self.assertTrue(self.apply(game,view,[2,0,1]).success)
        game=self.game();before=game.capture_undo_state()
        self.assertFalse(game.session.execute('reorder_draw_peek',preview_token='forged',order=[2,0,1]).success)
        self.assertEqual(game.capture_undo_state(),before)

    def test_latest_preview_and_actual_full_draw_order_must_match(self):
        game=self.game();old=self.peek(game);new=self.peek(game)
        self.assertNotEqual(old.token,new.token)
        self.assertEqual(self.apply(game,old,[2,0,1]).code,'stale_preview')
        self.assertTrue(self.apply(game,new,[2,0,1]).success)
        for index in (0,4):
            game=self.game();view=self.peek(game);game.deck.flat_deck[index]='CHANGED'
            before=game.capture_undo_state()
            self.assertEqual(self.apply(game,view,[2,0,1]).code,'stale_preview')
            self.assertEqual(game.capture_undo_state(),before)

    def test_turn_cycle_other_action_and_undo_never_revive_preview(self):
        for action in ('turn_cycle','draw_undo'):
            game=self.game();view=self.peek(game)
            if action=='turn_cycle':
                game.session.execute('end_turn');game.session.execute('end_turn')
            else:
                game.session.execute('draw_card');game.session.undo()
            self.assertEqual(game.current_player_index,0)
            self.assertEqual(self.apply(game,view,[2,0,1]).code,'stale_preview')

    def test_feature_parents_pending_and_one_card_preview(self):
        for options in (dict(allow_reorder_draw_peek=False),dict(allow_peek_draw_pile=False),dict(enable_special_actions=False)):
            game=self.game(**options)
            self.assertFalse(game.session.execute('reorder_draw_peek',preview_token='any',order=[1,0]).success)
        game=self.game(allow_reorder_draw_peek=False)
        self.assertEqual(self.peek(game).token,'')
        game=self.game();view=self.peek(game,count=1)
        self.assertFalse(self.apply(game,view,[0]).success)
        game=self.game();view=self.peek(game);game.pending_point_request=dict(requester=0,confirmed_by=[],delta=1)
        self.assertFalse(self.apply(game,view,[2,0,1]).success)

    def test_duplicate_labels_preserve_counts_and_remainder(self):
        game=self.game();game.deck.flat_deck=['SAME','SAME','B','TAIL']
        before=Counter(game.deck.flat_deck);view=self.peek(game)
        self.assertTrue(self.apply(game,view,[1,2,0]).success)
        self.assertEqual(game.deck.flat_deck,['SAME','B','SAME','TAIL'])
        self.assertEqual(Counter(game.deck.flat_deck),before)

    def test_failed_log_rolls_back_order_without_public_private_data(self):
        game=self.game();view=self.peek(game);before=game.capture_undo_state()
        with patch.object(game,'log_action',side_effect=ValueError('Failed')):
            result=self.apply(game,view,[2,0,1])
        self.assertFalse(result.success);self.assertEqual(game.capture_undo_state(),before)
        self.assertFalse(game.undo_stack);game.session.checkpoint_callback.assert_not_called()
        self.assertNotIn('SECRET_',repr(result))

    def test_save_preset_restart_and_legacy_never_persist_preview_capability(self):
        game=self.game();view=self.peek(game)
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'save.json';save_session(game,path)
            text=path.read_text(encoding='utf-8');self.assertNotIn(view.token,text)
            loaded=load_session(Game,path)
            self.assertTrue(loaded.allow_reorder_draw_peek)
            self.assertEqual(self.apply(loaded,view,[2,0,1]).code,'stale_preview')
            fresh=self.peek(loaded);self.assertTrue(self.apply(loaded,fresh,[2,0,1]).success)
            restarted=loaded.restart();self.assertTrue(restarted.allow_reorder_draw_peek)
            self.assertEqual(self.apply(restarted,fresh,[2,0,1]).code,'stale_preview')
            data=json.loads(text);del data['allow_reorder_draw_peek'];path.write_text(json.dumps(data),encoding='utf-8')
            self.assertFalse(load_session(Game,path).allow_reorder_draw_peek)
            values=dict(num_players=2,enable_special_actions=True,allow_peek_draw_pile=True,allow_reorder_draw_peek=True)
            path=Path(folder)/'preset.json';saved=save_preset(path,values)
            self.assertTrue(load_preset(path,saved).settings['allow_reorder_draw_peek'])
        self.assertIn('Reorder privately peeked',format_rules_overview(build_rules_overview(game)))
        with self.assertRaises(ValueError): validate_settings(dict(values,allow_reorder_draw_peek=1))

    def test_cli_reorders_last_private_preview_and_is_headless(self):
        game=self.game();out=io.StringIO();client=CLIClient(game,out,structured=True)
        client.command('peek 3');client.command('reorder-peek 3 1 2')
        self.assertEqual(game.deck.flat_deck,['SECRET_C','SECRET_A','SECRET_B','TAIL_D','TAIL_E'])
        public=[json.loads(line) for line in out.getvalue().splitlines() if json.loads(line)['type']=='result']
        self.assertNotIn('SECRET_',repr(public))
        self.assertIsNone(client.draw_peek_preview)
        args=['--players','2','--hand','0','--reorder-draw-peek','--json']
        with patch('portable_deck.cli.run_cli',return_value=0) as run: main(args)
        self.assertTrue(run.call_args.args[0].allow_peek_draw_pile)
        self.assertTrue(run.call_args.args[0].allow_reorder_draw_peek)
        script=f"import sys;from portable_deck.cli import main;main({args!r});assert 'tkinter' not in sys.modules"
        result=subprocess.run([sys.executable,'-B','-c',script],input='peek 3\nreorder-peek 3 1 2\nundo\nquit\n',
                              text=True,capture_output=True,timeout=30,cwd=Path(__file__).resolve().parents[1])
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertTrue(all(json.loads(line)['success'] for line in result.stdout.splitlines() if json.loads(line)['type']=='result'))
