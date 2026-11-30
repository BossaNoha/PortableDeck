import copy
import io
import json
import subprocess
import sys
import tempfile
import unittest
from dataclasses import FrozenInstanceError,asdict
from pathlib import Path
from unittest.mock import Mock,patch

from portable_deck.core.game import Game
from portable_deck.core.drawpeek import peek_draw_pile
from portable_deck.core.playersessionview import build_player_session_view
from portable_deck.core.rulesoverview import build_rules_overview,format_rules_overview
from portable_deck.core.settingsvalidation import validate_settings
from portable_deck.app.sessionstorage import save_session,load_session
from portable_deck.app.settingspresets import save_preset,load_preset
from portable_deck.cli import CLIClient,main


class DrawPeekTests(unittest.TestCase):
    def game(self, **options):
        game=Game(2,str(Path(__file__).resolve().parents[1]/'decks/demodeck.json'),enable_undo=True,
                  enable_special_actions=options.pop('enable_special_actions',True),
                  allow_peek_draw_pile=options.pop('allow_peek_draw_pile',True),**options)
        game.start(0)
        game.deck.flat_deck=['SECRET_A','SECRET_B','SECRET_C']
        game.session.checkpoint_callback=Mock(return_value=None)
        return game

    def test_private_immutable_top_first_copy_without_any_state_change(self):
        game=self.game();before=copy.deepcopy(game.capture_undo_state())
        result=game.session.execute('peek_draw_pile',count=2)
        self.assertTrue(result.success);self.assertFalse(result.changed)
        self.assertEqual(result.value.cards,('SECRET_A','SECRET_B'))
        self.assertEqual((result.value.viewer,result.value.draw_pile_id),(0,'main'))
        self.assertEqual(result.events,());self.assertEqual(result.messages,())
        self.assertNotIn('SECRET_',result.message)
        self.assertEqual(game.capture_undo_state(),before)
        self.assertFalse(game.undo_stack);game.session.checkpoint_callback.assert_not_called()
        with self.assertRaises(FrozenInstanceError): result.value.viewer=1
        game.deck.flat_deck[0]='OTHER'
        self.assertEqual(result.value.cards,('SECRET_A','SECRET_B'))

    def test_main_shared_and_owned_piles_respect_access(self):
        game=self.game()
        game.draw_piles.add('shared','Shared',['SHARED_TOP'])
        game.draw_piles.add('mine','Mine',['MINE_TOP'],owner=0)
        game.draw_piles.add('other','Other',['FORBIDDEN'],owner=1)
        for source,card in (('main','SECRET_A'),('shared','SHARED_TOP'),('mine','MINE_TOP')):
            self.assertEqual(peek_draw_pile(game,1,source).cards,(card,))
        for source in ('other','missing',None):
            result=game.session.execute('peek_draw_pile',count=1,draw_pile_id=source)
            self.assertFalse(result.success);self.assertIsNone(result.value)
            self.assertNotIn('FORBIDDEN',repr(result))
        game.current_player_index=1
        self.assertEqual(peek_draw_pile(game,1,'other').viewer,1)
        self.assertFalse(game.session.execute('peek_draw_pile',count=1,draw_pile_id='mine').success)

    def test_invalid_counts_never_return_partial_data_or_mutate(self):
        game=self.game();before=game.capture_undo_state()
        for count in (None,True,False,0,-1,1.5,'2',[],4):
            result=game.session.execute('peek_draw_pile',count=count)
            self.assertFalse(result.success);self.assertIsNone(result.value)
            self.assertNotIn('SECRET_',repr(result))
            self.assertEqual(game.capture_undo_state(),before)
        game.session.checkpoint_callback.assert_not_called()

    def test_disabled_pending_confirmation_offer_and_departure_block_peek(self):
        for reason in ('parent','feature','point','pot','offer','left','all_left'):
            game=self.game()
            if reason=='parent': game.enable_special_actions=False
            elif reason=='feature': game.allow_peek_draw_pile=False
            elif reason=='point': game.pending_point_request=dict(requester=0,confirmed_by=[],delta=1)
            elif reason=='pot': game.pending_pot_withdrawal=dict(requester=0,confirmed_by=[])
            elif reason=='offer': game.pending_shared_offer={'players':[0]}
            elif reason=='left': game.left_players=[0]
            else: game.left_players=[0,1]
            before=game.capture_undo_state()
            result=game.session.execute('peek_draw_pile',count=1)
            self.assertFalse(result.success);self.assertIsNone(result.value)
            self.assertEqual(game.capture_undo_state(),before)

    def test_peek_never_recycles_an_empty_pile(self):
        game=self.game(enable_linked_recycling=True,allow_recycle_discard_to_deck=True,
                       draw_pile_recycling={'main':dict(personal=False,pile_index=0,automatic=True)})
        game.deck.flat_deck.clear();game.discard_pile[:]=['DISCARD_SECRET','TOP']
        before=game.capture_undo_state()
        self.assertEqual(game.session.execute('peek_draw_pile',count=1).code,'empty_deck')
        self.assertEqual(game.capture_undo_state(),before)
        game.session.checkpoint_callback.assert_not_called()

    def test_private_result_is_absent_from_public_views_logs_saves_and_undo(self):
        game=self.game()
        game.session.execute('draw_card')
        before=copy.deepcopy(game.capture_undo_state());undo_count=len(game.undo_stack)
        result=game.session.execute('peek_draw_pile',count=1)
        self.assertEqual(result.value.cards,('SECRET_B',))
        for viewer in (0,1):
            self.assertNotIn('SECRET_B',json.dumps(asdict(build_player_session_view(game,viewer))))
        self.assertNotIn('SECRET_B',repr(game.history)+repr(game.game_log))
        self.assertEqual(len(game.undo_stack),undo_count)
        self.assertEqual(game.capture_undo_state(),before)
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'save.json';save_session(game,path)
            data=json.loads(path.read_text(encoding='utf-8'))
            self.assertNotIn('private_draw_peek',repr(data))
            self.assertNotIn('DrawPeekView',repr(data))
            loaded=load_session(Game,path)
        self.assertEqual(loaded.deck.flat_deck,game.deck.flat_deck)
        self.assertTrue(loaded.allow_peek_draw_pile)
        self.assertTrue(game.session.undo())
        self.assertEqual(game.deck.flat_deck,['SECRET_A','SECRET_B','SECRET_C'])

    def test_preset_restart_legacy_and_strict_flag(self):
        game=self.game()
        self.assertTrue(game.restart().allow_peek_draw_pile)
        values=dict(num_players=2,enable_special_actions=True,allow_peek_draw_pile=True)
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'preset.json';saved=save_preset(path,values)
            self.assertTrue(load_preset(path,saved).settings['allow_peek_draw_pile'])
            path=Path(folder)/'save.json';save_session(game,path)
            data=json.loads(path.read_text(encoding='utf-8'));del data['allow_peek_draw_pile']
            path.write_text(json.dumps(data),encoding='utf-8')
            self.assertFalse(load_session(Game,path).allow_peek_draw_pile)
        self.assertIn('Private peek at top draw cards',format_rules_overview(build_rules_overview(game)))
        with self.assertRaises(ValueError): validate_settings(dict(values,allow_peek_draw_pile=1))
        with self.assertRaises(ValueError): self.game(allow_peek_draw_pile=1)

    def test_cli_emits_cards_only_in_explicit_private_response(self):
        game=self.game();out=io.StringIO();client=CLIClient(game,out,structured=True)
        before=game.capture_undo_state()
        client.command('peek 2')
        records=[json.loads(line) for line in out.getvalue().splitlines()]
        public=next(r for r in records if r['type']=='result')
        self.assertTrue(public['success']);self.assertFalse(public['changed'])
        self.assertNotIn('SECRET_',json.dumps(public))
        private=next(r for r in records if r['type']=='private_draw_peek')
        self.assertEqual(private['preview']['cards'],['SECRET_A','SECRET_B'])
        self.assertEqual(game.capture_undo_state(),before)
        game.session.checkpoint_callback.assert_not_called()
        output=io.StringIO();CLIClient(game,output).command('peek 1')
        self.assertIn('Private peek',output.getvalue());self.assertIn('SECRET_A',output.getvalue())

    def test_cli_handoff_prevents_private_query(self):
        game=self.game();out=io.StringIO();client=CLIClient(game,out,structured=True,confirm_next_turn=True)
        client.command('end');client.command('peek 2')
        self.assertNotIn('SECRET_',out.getvalue())
        self.assertNotIn('private_draw_peek',out.getvalue())

    def test_cli_flag_and_named_source_are_headless(self):
        args=['--players','2','--hand','0','--draw-pile','mine','Mine','1','3','--peek-draw-pile','--json']
        with patch('portable_deck.cli.run_cli',return_value=0) as run: main(args)
        self.assertTrue(run.call_args.args[0].enable_special_actions)
        self.assertTrue(run.call_args.args[0].allow_peek_draw_pile)
        script=f"import sys;from portable_deck.cli import main;main({args!r});assert 'tkinter' not in sys.modules"
        result=subprocess.run([sys.executable,'-B','-c',script],input='source mine\npeek 2\nquit\n',
                              text=True,capture_output=True,timeout=30,cwd=Path(__file__).resolve().parents[1])
        self.assertEqual(result.returncode,0,result.stderr)
        records=[json.loads(line) for line in result.stdout.splitlines()]
        private=next(r['preview'] for r in records if r['type']=='private_draw_peek')
        self.assertEqual(private['draw_pile_id'],'mine');self.assertEqual(len(private['cards']),2)
