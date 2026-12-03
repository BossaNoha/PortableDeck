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
from portable_deck.core.chipoptions import build_chip_options
from portable_deck.core.rulesoverview import build_rules_overview,format_rules_overview
from portable_deck.core.settingsvalidation import validate_settings
from portable_deck.app.sessionstorage import save_session,load_session
from portable_deck.app.settingspresets import save_preset,load_preset
from portable_deck.cli import CLIClient,main


class PartialPotTests(unittest.TestCase):
    def game(self, players=3, **options):
        game=Game(players,str(Path(__file__).resolve().parents[2]/'decks/demodeck.json'),enable_undo=True,
                  enable_chip_accounts=options.pop('enable_chip_accounts',True),
                  allow_partial_pot_withdrawal=options.pop('allow_partial_pot_withdrawal',True),**options)
        game.start(0);game.chip_pot=100
        game.session.checkpoint_callback=Mock(return_value=None)
        return game

    def test_partial_payout_keeps_remainder_and_is_one_undo(self):
        game=self.game();before=copy.deepcopy(game.capture_undo_state())
        total=sum(game.chip_balances)+game.chip_pot
        result=game.session.execute('take_partial_pot',player_index=2,amount=40)
        self.assertTrue(result.success);self.assertEqual(game.chip_pot,60)
        self.assertEqual(game.chip_balances,[100,100,140])
        self.assertEqual(sum(game.chip_balances)+game.chip_pot,total)
        self.assertEqual(game.history[-1]['amount'],40)
        self.assertEqual(len(game.undo_stack),1);game.session.checkpoint_callback.assert_called_once_with(game)
        self.assertTrue(game.session.undo());self.assertEqual(game.capture_undo_state(),before)

    def test_full_pot_control_and_explicit_total_still_pay_everything(self):
        for action,parameters in (('take_pot',{}),('take_partial_pot',dict(amount=100))):
            game=self.game();result=game.session.execute(action,player_index=1,**parameters)
            self.assertTrue(result.success);self.assertEqual(game.chip_pot,0)
            self.assertEqual(game.chip_balances,[100,200,100])
        game=self.game(allow_partial_pot_withdrawal=False)
        self.assertTrue(game.session.execute('take_pot',player_index=1).success)

    def test_invalid_amount_or_recipient_never_mutates_or_pays_full_pot(self):
        for target,amount in ((None,20),(True,20),(-1,20),(3,20),(0,None),(0,True),(0,0),(0,-1),(0,1.5),(0,'20'),(0,101)):
            game=self.game();before=game.capture_undo_state()
            result=game.session.execute('take_partial_pot',player_index=target,amount=amount)
            self.assertFalse(result.success);self.assertEqual(game.capture_undo_state(),before)
            self.assertFalse(game.undo_stack);game.session.checkpoint_callback.assert_not_called()

    def test_parent_permission_empty_pot_and_pending_approval_block_payout(self):
        for reason in ('parent','feature','empty','pending','point','left','offer'):
            game=self.game()
            if reason=='parent': game.enable_chip_accounts=False
            elif reason=='feature': game.allow_partial_pot_withdrawal=False
            elif reason=='empty': game.chip_pot=0
            elif reason=='pending': game.pending_pot_withdrawal=dict(requester=0,recipient=1,confirmed_by=[],amount=20)
            elif reason=='point': game.pending_point_request=dict(requester=1,confirmed_by=[],delta=1)
            elif reason=='left': game.left_players=[0]
            else: game.pending_shared_offer={'players':[0]}
            before=game.capture_undo_state()
            self.assertFalse(game.session.execute('take_partial_pot',player_index=1,amount=20).success)
            self.assertEqual(game.capture_undo_state(),before)
            game.session.checkpoint_callback.assert_not_called()

    def test_approval_freezes_amount_and_recipient_until_all_voters_approve(self):
        game=self.game(require_pot_withdrawal_confirmation=True)
        self.assertTrue(game.session.execute('take_partial_pot',player_index=2,amount=40).success)
        self.assertEqual(game.pending_pot_withdrawal['amount'],40)
        self.assertEqual(game.chip_pot,100);self.assertEqual(game.chip_balances,[100]*3)
        self.assertFalse(game.session.execute('play_chips',amount=10).success)
        self.assertFalse(game.session.execute('take_pot',player_index=0).success)
        self.assertFalse(game.session.execute('take_partial_pot',player_index=0,amount=10).success)
        game.chip_pot=150
        game.session.execute('end_turn')
        notice=game.pot_confirmation_notification();self.assertEqual(notice.amount,40)
        self.assertEqual(notice.beneficiary,2);self.assertIn('40 chips',notice.message)
        self.assertTrue(game.session.execute('confirm_pot',approved=True).success)
        self.assertEqual(game.chip_pot,150)
        game.session.execute('end_turn')
        self.assertTrue(game.session.execute('confirm_pot',approved=True).success)
        self.assertEqual(game.chip_pot,110);self.assertEqual(game.chip_balances,[100,100,140])
        self.assertIsNone(game.pending_pot_withdrawal)
        self.assertTrue(game.session.undo())
        self.assertEqual(game.chip_pot,150);self.assertEqual(game.pending_pot_withdrawal['amount'],40)

    def test_rejection_and_single_active_player_preserve_approval_rules(self):
        game=self.game(require_pot_withdrawal_confirmation=True)
        game.session.execute('take_partial_pot',player_index=2,amount=40);game.session.execute('end_turn')
        self.assertTrue(game.session.execute('confirm_pot',approved=False).success)
        self.assertIsNone(game.pending_pot_withdrawal)
        self.assertEqual(game.chip_pot,100);self.assertEqual(game.chip_balances,[100]*3)
        game=self.game(players=1,require_pot_withdrawal_confirmation=True)
        self.assertTrue(game.session.execute('take_partial_pot',player_index=0,amount=25).success)
        self.assertEqual(game.chip_pot,75);self.assertIsNone(game.pending_pot_withdrawal)

    def test_changed_pot_is_revalidated_before_recording_approval(self):
        game=self.game(require_pot_withdrawal_confirmation=True)
        game.session.execute('take_partial_pot',player_index=2,amount=40);game.session.execute('end_turn')
        game.chip_pot=10;before=game.capture_undo_state()
        result=game.session.execute('confirm_pot',approved=True)
        self.assertFalse(result.success);self.assertEqual(result.code,'insufficient_pot')
        self.assertEqual(game.capture_undo_state(),before)
        self.assertTrue(game.session.execute('confirm_pot',approved=False).success)

    def test_shared_team_account_and_payout_below_minimum_bet(self):
        game=self.game(minimum_bet=50,enable_roles_teams=True,enable_teams=True,team_count=2,
                       player_teams=['team_1','team_1','team_2'],share_team_chips=True)
        total=sum(game.chip_balances)+game.chip_pot;balance=game.chip_balance(1)
        self.assertTrue(game.session.execute('take_partial_pot',player_index=1,amount=20).success)
        self.assertEqual(game.chip_balance(0),balance+20);self.assertEqual(game.chip_balance(1),balance+20)
        self.assertEqual(game.chip_pot,80);self.assertEqual(sum(game.chip_balances)+game.chip_pot,total)
        self.assertTrue(build_chip_options(game).take_partial_pot.allowed)

    def test_failure_rolls_back_account_and_pot(self):
        game=self.game();before=game.capture_undo_state()
        with patch.object(game,'record_event',side_effect=ValueError('Failed')):
            self.assertFalse(game.session.execute('take_partial_pot',player_index=2,amount=40).success)
        self.assertEqual(game.capture_undo_state(),before)
        self.assertFalse(game.undo_stack);game.session.checkpoint_callback.assert_not_called()

    def test_save_pending_resume_restart_presets_and_legacy_default(self):
        game=self.game(require_pot_withdrawal_confirmation=True,reset_chip_accounts_on_restart=False)
        game.session.execute('take_partial_pot',player_index=2,amount=40);game.session.execute('end_turn')
        game.session.execute('confirm_pot',approved=True);game.session.execute('end_turn')
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'save.json';save_session(game,path);loaded=load_session(Game,path)
            self.assertTrue(loaded.allow_partial_pot_withdrawal)
            self.assertEqual(loaded.pot_confirmation_notification().amount,40)
            self.assertTrue(loaded.session.execute('confirm_pot',approved=True).success)
            self.assertEqual(loaded.chip_pot,60)
            restarted=loaded.restart();self.assertTrue(restarted.allow_partial_pot_withdrawal)
            self.assertEqual(restarted.chip_pot,60);self.assertIsNone(restarted.pending_pot_withdrawal)
            data=json.loads(path.read_text(encoding='utf-8'));del data['allow_partial_pot_withdrawal']
            path.write_text(json.dumps(data),encoding='utf-8')
            self.assertFalse(load_session(Game,path).allow_partial_pot_withdrawal)
            values=dict(num_players=3,enable_chip_accounts=True,allow_partial_pot_withdrawal=True)
            path=Path(folder)/'preset.json';saved=save_preset(path,values)
            self.assertTrue(load_preset(path,saved).settings['allow_partial_pot_withdrawal'])
        self.assertIn('Partial pot withdrawals',format_rules_overview(build_rules_overview(game)))
        with self.assertRaises(ValueError): self.game(allow_partial_pot_withdrawal=1)
        with self.assertRaises(ValueError): validate_settings(dict(values,allow_partial_pot_withdrawal=1))

    def test_cli_flags_and_signed_validation_are_headless(self):
        game=self.game();out=io.StringIO();client=CLIClient(game,out,structured=True)
        client.command('pay-pot 2 30');self.assertEqual(game.chip_pot,70);self.assertEqual(game.chip_balances[1],130)
        args=['--players','2','--hand','0','--partial-pot-withdrawal','--json']
        with patch('portable_deck.cli.run_cli',return_value=0) as run: main(args)
        self.assertTrue(run.call_args.args[0].enable_chip_accounts)
        self.assertTrue(run.call_args.args[0].allow_partial_pot_withdrawal)
        script=f"import sys;from portable_deck.cli import main;main({args!r});assert 'tkinter' not in sys.modules"
        result=subprocess.run([sys.executable,'-B','-c',script],input='bet 50\npay-pot 2 20\nundo\nquit\n',
                              text=True,capture_output=True,timeout=30,cwd=Path(__file__).resolve().parents[2])
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertTrue(all(json.loads(line)['success'] for line in result.stdout.splitlines() if json.loads(line)['type']=='result'))
