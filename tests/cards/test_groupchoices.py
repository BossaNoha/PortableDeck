import io
import json
import unittest
from pathlib import Path

from portable_deck.cli import CLIClient
from portable_deck.core.game import Game
from portable_deck.core.gamesession import export_session, restore_session


def group_game(**options):
    game = Game(3, str(Path(__file__).resolve().parents[2] / "decks/demodeck.json"),
                enable_undo=True, enable_table=True, allow_play_in_front_of_players=True,
                enable_personal_piles=True, personal_pile_count=1,
                personal_pile_settings=[[{"visibility": "private", "access": "none"}] for _ in range(3)],
                **options)
    game.start(0)
    for index, player in enumerate(game.players, 1):
        player.hand[:] = [f"Hand{index}-A", f"Hand{index}-B", f"Hand{index}-C"]
        game.personal_piles[index - 1][0][:] = [f"Phase{index}-A", f"Phase{index}-B"]
    return game


class GroupChoiceCLITests(unittest.TestCase):
    def setUp(self):
        self.attach(group_game())

    def attach(self, game):
        self.game = game
        self.output = io.StringIO()
        self.cli = CLIClient(game, self.output, structured=True, confirm_next_turn=True)

    def send(self, command, *, code=None):
        self.output.seek(0)
        self.output.truncate()
        self.cli.command(command)
        rows = [json.loads(line) for line in self.output.getvalue().splitlines()]
        results = [row for row in rows if row["type"] == "result"]
        if results:
            if code:
                self.assertEqual(results[0]["code"], code)
                self.assertFalse(results[0]["success"])
            else:
                self.assertTrue(results[0]["success"], rows)
        elif code:
            self.assertEqual(rows[0]["code"], code)
        return rows

    def handoff(self):
        self.send("end")
        self.send("vote 123", code="invalid_command")
        self.send("ready")

    def test_anonymous_single_cards_and_shared_draw_workaround(self):
        self.game.draw_piles.add("responses", "Responses")
        self.send("open-anonymous")
        self.send("source responses")
        for index in range(1, 4):
            self.assertNotIn(f"Hand{index}-B", repr(self.send("submit-card 2")))
            if index < 3:
                self.send("reveal-group", code="missing_submissions")
                self.handoff()
        rows = self.send("reveal-group")
        for index in range(1, 4):
            self.assertIn(f"Hand{index}-B", repr(rows))
        self.assertNotIn("Player", repr(rows))
        phase_event = self.game.history[-1]
        self.assertEqual(set(phase_event), {"action", "player", "choices"})
        self.send("close-group")
        self.assertCountEqual(self.game.draw_piles.get("responses").cards,
                              [f"Hand{index}-B" for index in range(1, 4)])

        # The existing empty shared source can break the trace for single cards
        # only when private insertion is followed by a shuffle before reveal.
        workaround = group_game(enable_special_actions=True, allow_insert_private_draw=True,
                                allow_shuffle_draw_deck=True)
        workaround.draw_piles.add("responses", "Responses")
        self.attach(workaround)
        self.send("source responses")
        for index in range(1, 4):
            self.assertNotIn(f"Hand{index}-A", repr(self.send("insert-private 1 1")))
            if index < 3:
                self.handoff()
        self.send("shuffle")
        self.assertCountEqual(workaround.draw_piles.get("responses").cards,
                              [f"Hand{index}-A" for index in range(1, 4)])
        self.assertTrue(all("Hand" not in line for line in workaround.game_log))

    def test_bundles_preserve_order_and_winner_after_save(self):
        self.send("open-responses 2")
        self.send("submit-response 1 1", code="invalid_submission")
        for index in range(3):
            self.send("submit-response 3 1")
            if index < 2:
                self.handoff()
        self.attach(restore_session(Game, json.loads(json.dumps(export_session(self.game)))))
        rows = self.send("reveal-group")
        choices = self.game.history[-1]["choices"]
        self.assertCountEqual(choices, [[f"Hand{index}-C", f"Hand{index}-A"] for index in range(1, 4)])
        self.assertNotIn("Player", repr(rows))
        winner = self.game.players[self.game.group_round["entries"][0]["author"]].name
        rows = self.send("choose-response 1")
        self.assertIn(winner, repr(rows))
        self.send("choose-response 2", code="winner_already_chosen")
        self.send("close-group")
        self.send("undo", code="empty_undo")

    def test_ballot_kinds_and_disclosure(self):
        for kind, disclosure, votes, expected in (
            ("number", "summary", ["-913", "-913", "42"], [("-913", 2), ("42", 1)]),
            ("yes-no", "summary", ["yes", "no", "yes"], [("no", 1), ("yes", 2)]),
            ("player", "named", ["3", "1", "3"],
             [("Player1", "3. Player3"), ("Player2", "1. Player1"), ("Player3", "3. Player3")]),
        ):
            with self.subTest(kind=kind):
                self.attach(group_game())
                self.send(f"open-ballot {kind} {disclosure}")
                self.send("vote nonsense", code="invalid_vote")
                for index, vote in enumerate(votes):
                    public = self.send(f"vote {vote}")
                    self.assertNotIn("Ballot totals", repr(public))
                    self.assertEqual(self.game.history[-1], {"action": "group_submit", "player": "", "count": index + 1})
                    self.send(f"vote {vote}", code="already_submitted")
                    if index < 2:
                        self.handoff()
                self.send("reveal-group")
                self.assertEqual(self.game.history[-1]["results"], expected)
                self.send("close-group")

    def test_joint_selection_then_rotate_both_directions(self):
        self.send("open-selection 1")
        self.send("select-cards 2")
        self.send("reveal-group", code="missing_submissions")
        self.send("select-cards 1", code="already_submitted")
        self.send("pass-hands left", code="group_round_pending")
        self.assertFalse(self.game.table_cards)
        for _ in range(2):
            self.handoff()
            self.send("select-cards 2")
        self.send("reveal-group")
        self.assertEqual([(card["position"][0], card["card"]) for card in self.game.table_cards],
                         [(0, "Hand1-B"), (1, "Hand2-B"), (2, "Hand3-B")])
        self.attach(restore_session(Game, json.loads(json.dumps(export_session(self.game)))))
        self.send("close-group")
        self.game.players[0].revealed_indices = {1}
        self.send("pass-hands left")
        self.assertEqual([player.hand for player in self.game.players],
                         [["Hand3-A", "Hand3-C"], ["Hand1-A", "Hand1-C"], ["Hand2-A", "Hand2-C"]])
        self.assertEqual(self.game.players[1].revealed_indices, {1})
        self.send("pass-hands right")
        self.assertEqual([player.hand for player in self.game.players],
                         [[f"Hand{index}-A", f"Hand{index}-C"] for index in range(1, 4)])
        self.assertEqual(self.game.players[0].revealed_indices, {1})

    def test_failed_table_reveal_keeps_cards_sealed_and_checkpoint_clears_undo(self):
        game = group_game(enable_table_limits=True, max_table_rows=3, max_table_columns=1)
        self.attach(game)
        checkpoints = []
        game.session.checkpoint_callback = lambda game: checkpoints.append(export_session(game))
        self.send("open-selection 1")
        for _ in range(2):
            self.send("select-cards 1")
            self.handoff()
        self.send("select-cards 1")
        game.table_cards.append({"player": "Setup", "card": "Blocking", "face_up": True, "position": [1, 0]})
        before = game.capture_undo_state()
        self.send("reveal-group", code="table_full")
        self.assertEqual(game.capture_undo_state(), before)
        game.table_cards.clear()
        result = game.session.run(lambda: game.session.execute("group_reveal"))
        self.assertTrue(result.success)
        self.send("close-group")
        self.assertTrue(checkpoints[-1]["enable_undo"])
        self.assertFalse(checkpoints[-1]["undo_stack"])

    def test_phases_are_private_and_reusable(self):
        before = [player.hand.copy() for player in self.game.players]
        self.send("open-phases 3", code="missing_phase_set")
        self.send("open-phases 1")
        for index in range(1, 4):
            private = self.send("phase-cards 1")[0]
            self.assertEqual(private["phase_cards"], [f"Phase{index}-A", f"Phase{index}-B"])
            self.assertNotIn(f"Phase{index}-B", repr(self.send("select-phases 1 2")))
            if index < 3:
                self.handoff()
        self.send("reveal-group")
        self.assertEqual(self.game.history[-1]["choices"],
                         [(f"Player{index}", [f"Phase{index}-B"]) for index in range(1, 4)])
        self.send("close-group")
        self.assertEqual([player.hand for player in self.game.players], before)
        self.assertEqual(self.game.personal_piles,
                         [[[f"Phase{index}-A", f"Phase{index}-B"]] for index in range(1, 4)])
