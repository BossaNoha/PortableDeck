import concurrent.futures
import json
from pathlib import Path
import subprocess
import sys
import threading
import time
import tkinter as tk
import unittest
from urllib.error import HTTPError

from portable_deck.core.deck import Deck
from portable_deck.core.livegame import LiveGame
from portable_deck.live import LiveClient, LiveHost
from portable_deck.ui.livegameui import LiveWindow


ROOT = Path(__file__).resolve().parents[1]


class LiveGameTests(unittest.TestCase):
    def setUp(self):
        self.now = 100
        deck = Deck.from_definition({"types": ["Test"], "cards": [[str(i) for i in range(20)]]})
        game = LiveGame(deck, ["Ada", "Bob"], 3, 2, clock=lambda: self.now)
        server = LiveHost(("127.0.0.1", 0), game)
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        self.url = f"http://127.0.0.1:{server.server_port}"
        self.tickets = list(server.tickets)
        self.ada, self.bob = (LiveClient(self.url, ticket) for ticket in self.tickets)

    def cli(self, seat, *commands):
        result = subprocess.run(
            [sys.executable, "-m", "portable_deck.live", "cli", self.url, self.tickets[seat]],
            input="\n".join(commands) + "\nquit\n", capture_output=True, text=True,
            cwd=ROOT, timeout=10,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return [json.loads(line) for line in result.stdout.splitlines()]

    def test_cli_private_hands_shared_clock_and_claims(self):
        ada, waiting, started = self.cli(0, "show", "draw", "start 5")
        bob, rejected, played = self.cli(1, "show", "pause", "play 1 1 0 0")
        self.assertFalse(waiting["success"])
        self.assertFalse(rejected["success"])
        self.assertTrue(played["success"])
        self.assertEqual(len(bob["view"]["hand"]), 3)
        self.assertEqual(len(played["view"]["hand"]), 2)
        self.assertNotEqual(bob["view"]["hand"], ada["view"]["hand"])
        self.assertTrue(set(ada["view"]["hand"]).isdisjoint(bob["view"]["hand"]))
        for card in bob["view"]["hand"]:
            self.assertNotIn(json.dumps(card), json.dumps(started["view"]))
        with self.assertRaises(HTTPError) as error:
            LiveClient(self.url, "incorrect").execute("show")
        self.assertEqual(error.exception.code, 403)

        self.now = 102
        claim, pause = self.cli(0, "claim 1 1", "pause")
        self.assertEqual(claim["view"]["claims"]["1"], {"player": "Ada", "status": "pending"})
        self.assertEqual(pause["view"]["timing"], {"phase": "paused", "seconds_left": 3})
        self.now = 200
        blocked, unauthorized = self.cli(1, "claim 1 2", "judge 1 2 reject")
        self.assertFalse(blocked["success"])
        self.assertFalse(unauthorized["success"])
        penalty, resume = self.cli(0, "judge 1 2 reject", "resume")
        self.assertEqual(penalty["view"]["penalties"], {"Ada": 1, "Bob": 0})
        self.assertEqual(resume["view"]["timing"]["seconds_left"], 3)
        claim, = self.cli(1, "claim 1 3")
        self.assertTrue(claim["success"])
        self.now = 203
        late, verdict, status = self.cli(0, "draw", "judge 1 4 accept", "show")
        self.assertFalse(late["success"])
        self.assertEqual(verdict["view"]["claims"]["1"], {"player": "Bob", "status": "accepted"})
        self.assertEqual(status["view"]["timing"]["phase"], "expired")
        log = "\n".join(status["view"]["log"])
        self.assertEqual(log.count("expired."), 1)
        self.assertIn("received 1 penalty point", log)
        self.assertIn("Bob: Claimed slot 1 first.", log)

    def test_racing_plays_and_claims_refuse_stale_intent(self):
        self.assertTrue(self.ada.execute("start")["success"])

        def race(*args):
            ready = threading.Barrier(2)
            def send(client):
                ready.wait(timeout=5)
                return client.execute(*args)
            with concurrent.futures.ThreadPoolExecutor(2) as pool:
                futures = [pool.submit(send, client) for client in (self.ada, self.bob)]
                return [future.result(timeout=5) for future in futures]

        self.assertFalse(self.ada.execute("play", "100", "1", "0", "0")["success"])
        a, b = race("play", "1", "1", "0", "0")
        winner, loser = (a, b) if a["success"] else (b, a)
        self.assertTrue(winner["success"])
        self.assertFalse(loser["success"])
        self.assertEqual(len(loser["view"]["hand"]), 3)
        self.assertEqual(loser["view"]["slots"], winner["view"]["slots"])
        winning_client = self.ada if a["success"] else self.bob
        self.assertFalse(winning_client.execute("play", "1", "2", "0", "0")["success"])
        a, b = race("claim", "1", "1")
        self.assertEqual(sum(result["success"] for result in (a, b)), 1)
        self.assertEqual(a["view"]["claims"], b["view"]["claims"])
        self.assertEqual(a["view"]["slot_versions"], [2, 0])

    def test_two_live_tk_windows_share_play_clock_and_claims(self):
        try:
            root = tk.Tk()
        except tk.TclError as error:
            self.skipTest(f"Tk display unavailable: {error}")
        self.addCleanup(root.destroy)
        frames = [tk.Toplevel(root), tk.Toplevel(root)]
        ada, bob = [LiveWindow(frame, client) for frame, client in zip(frames, (self.ada, self.bob))]

        def cleanup_windows():
            ada.close()
            bob.close()
        self.addCleanup(cleanup_windows)

        def until(predicate):
            limit = time.monotonic() + 5
            while time.monotonic() < limit:
                root.update()
                if predicate():
                    return
                time.sleep(0.01)
            self.fail(f"Tk update timed out: {ada.message.get()} / {bob.message.get()}")

        until(lambda: ada.view and bob.view)
        self.assertNotEqual(ada.hand.get(0, "end"), bob.hand.get(0, "end"))
        self.assertFalse(bob.clock_controls.winfo_ismapped())
        self.assertEqual(bob.play_button.cget("state"), "disabled")
        ada.duration.insert(0, "5")
        ada.start_button.invoke()
        until(lambda: bob.view["timing"]["phase"] == "running")
        bob.hand.selection_set(0)
        bob.table.selection_set(0)
        bob.play_button.invoke()
        until(lambda: ada.view["slot_versions"][0] == 1 and len(bob.view["hand"]) == 2)
        ada.table.selection_set(0)
        ada.claim_button.invoke()
        until(lambda: "Ada: pending" in bob.table.get(0))
        ada.pause_button.invoke()
        until(lambda: bob.view["timing"]["phase"] == "paused")
        self.assertEqual(bob.claim_button.cget("state"), "disabled")
        ada.table.selection_set(0)
        reject = next(widget for widget in ada.clock_controls.winfo_children()
                      if isinstance(widget, tk.Button) and widget.cget("text") == "Reject claim")
        reject.invoke()
        until(lambda: bob.view["penalties"]["Ada"] == 1)
        self.assertIn("received 1 penalty point", "\n".join(bob.log.get(0, "end")))
        ada.resume_button.invoke()
        until(lambda: bob.view["timing"]["phase"] == "running")
        self.now = 106
        until(lambda: bob.view["timing"]["phase"] == "expired")
        self.assertEqual(bob.draw_button.cget("state"), "disabled")
