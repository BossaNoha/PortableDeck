import copy
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock,patch

from portable_deck.core.game import Game
from portable_deck.core.selection import SelectionState
from portable_deck.core.selectionsnapshot import build_selection_snapshot
from portable_deck.core.playerview import build_player_hands_view
from portable_deck.core.rulesoverview import build_rules_overview,format_rules_overview
from portable_deck.core.settingsvalidation import validate_settings
from portable_deck.app.sessionstorage import save_session,load_session
from portable_deck.app.settingspresets import save_preset,load_preset
from portable_deck.cli import CLIClient,main


class HandOrderingTests(unittest.TestCase):
    def game(self, **options):
        game=Game(2,str(Path(__file__).resolve().parents[2]/'decks/demodeck.json'),enable_undo=True,
                  allow_hand_reordering=options.pop('allow_hand_reordering',True),**options)
        game.start(0);game.players[0].hand=['PRIVATE_A','PRIVATE_B','PRIVATE_C','PRIVATE_D']
        game.players[0].revealed_indices={0,3};game.players[1].hand=['OTHER']
        game.session.checkpoint_callback=Mock(return_value=None)
        return game

    def test_move_to_final_position_preserves_other_cards_and_reveals(self):
        for source,target,order,revealed in ((0,2,[1,2,0,3],{2,3}),(3,0,[3,0,1,2],{0,1}),
                                            (1,2,[0,2,1,3],{0,3}),(2,1,[0,2,1,3],{0,3})):
            game=self.game();before=copy.deepcopy(game.capture_undo_state())
            result=game.session.execute('move_hand_card',card_index=source,target_index=target)
            self.assertTrue(result.success);self.assertEqual(result.value,target)
            self.assertEqual(game.players[0].hand,[before['players'][0]['hand'][i] for i in order])
            self.assertEqual(game.players[0].revealed_indices,revealed)
            self.assertEqual(game.players[1].hand,['OTHER'])
            self.assertEqual(game.deck.flat_deck,before['remaining_deck'])
            self.assertEqual(game.cards_drawn_this_turn,before['cards_drawn_this_turn'])
            self.assertNotIn('PRIVATE_',repr(result.events)+repr(result.messages))
            game.session.checkpoint_callback.assert_called_once_with(game)
            self.assertEqual(len(game.undo_stack),1)
            self.assertTrue(game.session.undo())
            self.assertEqual(game.capture_undo_state(),before)

    def test_publicly_revealed_card_stays_visible_at_new_position(self):
        game=self.game()
        self.assertTrue(game.session.execute('move_hand_card',card_index=0,target_index=2).success)
        view=build_player_hands_view(game,1).hands[0]
        self.assertEqual([slot.card for slot in view.cards],[None,None,'PRIVATE_A','PRIVATE_D'])
        self.assertEqual([slot.index for slot in view.cards if slot.revealed],[2,3])

    def test_equal_labels_invalidate_selection_and_undo_restores_revealed_instance(self):
        game=self.game();game.players[0].hand=['SAME']*3;game.players[0].revealed_indices={0}
        before=build_selection_snapshot(game)
        state=SelectionState();state.synchronize(before);state.select_hand(0)
        self.assertTrue(game.session.execute('move_hand_card',card_index=0,target_index=2).success)
        moved=build_selection_snapshot(game)
        self.assertNotEqual(moved.hand_revision,before.hand_revision)
        self.assertEqual(moved.table_revision,before.table_revision)
        state.synchronize(moved);self.assertIsNone(state.hand_index)
        self.assertEqual(game.players[0].revealed_indices,{2})
        game.session.execute('draw_card');game.session.undo()
        before_undo=build_selection_snapshot(game)
        state.synchronize(before_undo);state.select_hand(2)
        self.assertTrue(game.session.undo())
        restored=build_selection_snapshot(game)
        self.assertNotEqual(restored.hand_revision,before_undo.hand_revision)
        state.synchronize(restored);self.assertIsNone(state.hand_index)
        self.assertEqual(game.players[0].hand,['SAME']*3)
        self.assertEqual(game.players[0].revealed_indices,{0})

    def test_invalid_or_unchanged_position_rejects_without_mutation(self):
        for source,target in ((None,1),(True,1),(-1,1),(4,1),(0,None),(0,True),(0,-1),(0,4),(0,1.5),(1,1)):
            game=self.game();before=game.capture_undo_state()
            self.assertFalse(game.session.execute('move_hand_card',card_index=source,target_index=target).success)
            self.assertEqual(game.capture_undo_state(),before)
            game.session.checkpoint_callback.assert_not_called();self.assertFalse(game.undo_stack)

    def test_disabled_short_hands_pending_and_departed_players_are_blocked(self):
        for reason in ('disabled','empty','one','left','all_left','point','offer'):
            game=self.game()
            if reason=='disabled': game.allow_hand_reordering=False
            elif reason=='empty': game.players[0].hand=[]
            elif reason=='one': game.players[0].hand=['ONE']
            elif reason=='left': game.left_players=[0]
            elif reason=='all_left': game.left_players=[0,1]
            elif reason=='point': game.pending_point_request=dict(requester=1,confirmed_by=[],delta=1)
            else: game.pending_shared_offer={'players':[0]}
            before=game.capture_undo_state()
            self.assertFalse(game.session.execute('move_hand_card',card_index=0,target_index=1).success)
            self.assertEqual(game.capture_undo_state(),before)
            game.session.checkpoint_callback.assert_not_called()

    def test_only_current_hand_is_rearranged(self):
        game=self.game();game.current_player_index=1;game.players[1].hand=['X','Y']
        original=game.players[0].hand.copy()
        self.assertTrue(game.session.execute('move_hand_card',card_index=0,target_index=1).success)
        self.assertEqual(game.players[1].hand,['Y','X']);self.assertEqual(game.players[0].hand,original)

    def test_failure_after_moving_restores_order_and_reveals(self):
        game=self.game();before=game.capture_undo_state()
        with patch.object(game,'log_action',side_effect=ValueError('Failed')):
            self.assertFalse(game.session.execute('move_hand_card',card_index=0,target_index=3).success)
        self.assertEqual(game.capture_undo_state(),before)
        self.assertFalse(game.undo_stack);game.session.checkpoint_callback.assert_not_called()

    def test_save_undo_restart_and_legacy_default(self):
        game=self.game();game.session.execute('move_hand_card',card_index=0,target_index=2)
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'save.json';save_session(game,path);loaded=load_session(Game,path)
            self.assertTrue(loaded.allow_hand_reordering)
            self.assertEqual(loaded.players[0].hand,game.players[0].hand)
            self.assertEqual(loaded.players[0].revealed_indices,{2,3})
            self.assertTrue(loaded.session.undo())
            self.assertEqual(loaded.players[0].hand,['PRIVATE_A','PRIVATE_B','PRIVATE_C','PRIVATE_D'])
            self.assertEqual(loaded.players[0].revealed_indices,{0,3})
            self.assertTrue(loaded.restart().allow_hand_reordering)
            data=json.loads(path.read_text(encoding='utf-8'));del data['allow_hand_reordering']
            path.write_text(json.dumps(data),encoding='utf-8')
            legacy=load_session(Game,path)
            self.assertFalse(legacy.allow_hand_reordering)
            self.assertEqual(legacy.players[0].hand,game.players[0].hand)

    def test_presets_validation_and_rules(self):
        values=dict(num_players=2,allow_hand_reordering=True)
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'preset.json';saved=save_preset(path,values)
            self.assertTrue(load_preset(path,saved).settings['allow_hand_reordering'])
        self.assertIn('Move cards within your hand',format_rules_overview(build_rules_overview(self.game())))
        with self.assertRaises(ValueError): self.game(allow_hand_reordering=1)
        with self.assertRaises(ValueError): validate_settings(dict(values,allow_hand_reordering=1))

    def test_cli_moves_cards_with_one_based_positions_without_tk(self):
        game=self.game();client=CLIClient(game,io.StringIO(),structured=True)
        client.command('move-hand 1 3')
        self.assertEqual(game.players[0].hand,['PRIVATE_B','PRIVATE_C','PRIVATE_A','PRIVATE_D'])
        args=['--players','2','--hand','3','--reorder-hand','--json']
        with patch('portable_deck.cli.run_cli',return_value=0) as run: main(args)
        self.assertTrue(run.call_args.args[0].allow_hand_reordering)
        script=f"import sys;from portable_deck.cli import main;main({args!r});assert 'tkinter' not in sys.modules"
        result=subprocess.run([sys.executable,'-B','-c',script],input='move-hand 1 3\nundo\nquit\n',
                              text=True,capture_output=True,timeout=30,cwd=Path(__file__).resolve().parents[2])
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertTrue(all(json.loads(line)['success'] for line in result.stdout.splitlines() if json.loads(line)['type']=='result'))
