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
from portable_deck.core.actionavailability import action_availability
from portable_deck.core.rulesoverview import build_rules_overview,format_rules_overview
from portable_deck.core.settingsvalidation import validate_settings
from portable_deck.app.sessionstorage import save_session,load_session
from portable_deck.app.settingspresets import save_preset,load_preset
from portable_deck.cli import CLIClient,main


class CustomScoreTests(unittest.TestCase):
    def game(self, players=3, **options):
        game=Game(players,str(Path(__file__).resolve().parents[2]/'decks/demodeck.json'),
                  score_enabled=options.pop('score_enabled',True),enable_undo=True,
                  allow_custom_score_changes=options.pop('allow_custom_score_changes',True),**options)
        game.start(0)
        game.session.checkpoint_callback=Mock(return_value=None)
        return game

    def test_signed_values_logs_one_undo_and_checkpoint(self):
        for delta in (120,-30,1,-1,10**12):
            game=self.game(allow_reduce_score=True)
            before=copy.deepcopy(game.capture_undo_state())
            result=game.session.execute('change_score',delta=delta)
            self.assertTrue(result.success)
            self.assertEqual(game.scores,[delta,0,0])
            self.assertEqual(game.history[-1]['delta'],delta)
            self.assertIn(f'{delta:+d}',game.game_log[-1])
            self.assertEqual(len(game.undo_stack),1)
            game.session.checkpoint_callback.assert_called_once_with(game)
            self.assertTrue(game.session.undo())
            self.assertEqual(game.capture_undo_state(),before)

    def test_invalid_values_disabled_features_and_negative_permission_do_not_mutate(self):
        for delta in (None,True,False,0,1.5,'120',[],{}):
            game=self.game(allow_reduce_score=True)
            before=game.capture_undo_state()
            result=game.session.execute('change_score',delta=delta)
            self.assertFalse(result.success)
            self.assertEqual(result.code,'invalid_score_change')
            self.assertEqual(game.capture_undo_state(),before)
            game.session.checkpoint_callback.assert_not_called()
        for options,delta in ((dict(allow_custom_score_changes=False),120),(dict(score_enabled=False),120),({},-30)):
            game=self.game(**options);before=game.capture_undo_state()
            self.assertFalse(game.session.execute('change_score',delta=delta).success)
            self.assertEqual(game.capture_undo_state(),before)
            game.session.checkpoint_callback.assert_not_called()

    def test_legacy_point_and_reduce_still_work_when_custom_disabled(self):
        game=self.game(allow_custom_score_changes=False,allow_reduce_score=True)
        self.assertTrue(game.session.execute('request_point').success)
        self.assertEqual(game.scores[0],1)
        self.assertTrue(game.session.execute('reduce_score').success)
        self.assertEqual(game.scores[0],0)
        self.assertFalse(action_availability(game,'change_score').allowed)
        with self.assertRaises(ValueError): game.request_point(120)

    def test_approval_applies_exact_amount_only_after_all_active_players(self):
        for delta in (120,-30):
            game=self.game(require_point_confirmation=True,allow_reduce_score=True)
            self.assertTrue(game.session.execute('change_score',delta=delta).success)
            self.assertEqual(game.scores,[0,0,0])
            self.assertEqual(game.pending_point_request['delta'],delta)
            self.assertFalse(game.session.execute('change_score',delta=5).success)
            game.session.execute('end_turn')
            prompt=game.score_confirmation_notification()
            self.assertEqual(prompt.delta,delta)
            self.assertIn(f'{delta:+d}',prompt.message)
            self.assertTrue(game.session.execute('confirm_point',approved=True).success)
            self.assertEqual(game.scores,[0,0,0])
            game.session.execute('end_turn')
            self.assertTrue(game.session.execute('confirm_point',approved=True).success)
            self.assertEqual(game.scores,[delta,0,0])
            self.assertIsNone(game.pending_point_request)
            self.assertEqual(game.history[-1]['delta'],delta)
            self.assertTrue(game.session.undo())
            self.assertEqual(game.scores,[0,0,0])
            self.assertEqual(game.pending_point_request['delta'],delta)

    def test_rejection_or_no_other_players_keeps_confirmation_behavior(self):
        game=self.game(require_point_confirmation=True)
        game.session.execute('change_score',delta=120);game.session.execute('end_turn')
        self.assertTrue(game.session.execute('confirm_point',approved=False).success)
        self.assertEqual(game.scores,[0,0,0]);self.assertIsNone(game.pending_point_request)
        for players,left in ((1,[]),(3,[1,2])):
            game=self.game(players=players,require_point_confirmation=True)
            game.left_players=left
            self.assertTrue(game.session.execute('change_score',delta=120).success)
            self.assertEqual(game.scores[0],120);self.assertIsNone(game.pending_point_request)

    def test_team_scores_and_threshold_notifications_use_actual_delta(self):
        game=self.game(enable_roles_teams=True,enable_teams=True,team_count=2,
                       player_teams=['team_1','team_1','team_2'],share_team_score=True,enable_team_score=True,
                       enable_target_score=True,target_score=100,enable_score_warning=True,score_warning=80)
        self.assertTrue(game.session.execute('change_score',delta=120).success)
        self.assertEqual(game.scores,[120,120,0])
        self.assertEqual(game.team_scores,{'team_1':120,'team_2':0})
        game.current_player_index=2
        self.assertTrue(any('target score' in notice.message for notice in game.score_notifications()))

    def test_failed_score_application_restores_transaction(self):
        game=self.game()
        before=game.capture_undo_state()
        def fail(player,delta):
            game.scores[player]+=delta
            raise ValueError('Failed')
        with patch.object(game,'award_point',side_effect=fail):
            self.assertFalse(game.session.execute('change_score',delta=120).success)
        self.assertEqual(game.capture_undo_state(),before)
        self.assertFalse(game.undo_stack);game.session.checkpoint_callback.assert_not_called()

    def test_save_pending_request_resume_undo_restart_and_legacy_flag(self):
        game=self.game(require_point_confirmation=True)
        game.session.execute('change_score',delta=120);game.session.execute('end_turn')
        game.session.execute('confirm_point',approved=True);game.session.execute('end_turn')
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'save.json';save_session(game,path);loaded=load_session(Game,path)
            self.assertTrue(loaded.allow_custom_score_changes)
            self.assertEqual(loaded.pending_point_request['delta'],120)
            self.assertTrue(loaded.session.execute('confirm_point',approved=True).success)
            self.assertEqual(loaded.scores,[120,0,0])
            self.assertTrue(loaded.session.undo())
            self.assertEqual(loaded.scores,[0,0,0])
            restarted=loaded.restart();self.assertTrue(restarted.allow_custom_score_changes)
            self.assertIsNone(restarted.pending_point_request)
            state=json.loads(path.read_text(encoding='utf-8'));del state['allow_custom_score_changes']
            path.write_text(json.dumps(state),encoding='utf-8')
            self.assertFalse(load_session(Game,path).allow_custom_score_changes)

    def test_preset_validation_and_overview(self):
        values=dict(num_players=3,enable_score_counter=True,allow_custom_score_changes=True,allow_reduce_score=True)
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'preset.json';saved=save_preset(path,values);loaded=load_preset(path,saved).settings
        self.assertTrue(loaded['allow_custom_score_changes'])
        self.assertIn('Custom whole-number score changes',format_rules_overview(build_rules_overview(self.game())))
        with self.assertRaises(ValueError): validate_settings(dict(values,allow_custom_score_changes=1))
        with self.assertRaises(ValueError): self.game(allow_custom_score_changes=1)

    def test_cli_signed_score_flags_and_headless_commands(self):
        game=self.game(allow_reduce_score=True);out=io.StringIO();client=CLIClient(game,out,structured=True)
        client.command('score +120');client.command('score -30')
        self.assertEqual(game.scores,[90,0,0])
        client.command('score 0');self.assertEqual(game.scores,[90,0,0])
        args=['--players','2','--hand','0','--custom-score-changes','--allow-score-reduction','--json']
        with patch('portable_deck.cli.run_cli',return_value=0) as run: main(args)
        self.assertTrue(run.call_args.args[0].score_enabled)
        self.assertTrue(run.call_args.args[0].allow_reduce_score)
        script=f"import sys;from portable_deck.cli import main;main({args!r});assert 'tkinter' not in sys.modules"
        result=subprocess.run([sys.executable,'-B','-c',script],input='score +120\nscore -30\nshow\nquit\n',
                              capture_output=True,text=True,timeout=30,cwd=Path(__file__).resolve().parents[2])
        self.assertEqual(result.returncode,0,result.stderr)
        records=[json.loads(line) for line in result.stdout.splitlines()]
        self.assertTrue(all(r['success'] for r in records if r['type']=='result'))
