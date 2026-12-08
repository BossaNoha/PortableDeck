"""HTTP host and command-line client for live Portable Deck games."""
import argparse
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import secrets
import shlex
import sys
from urllib.request import ProxyHandler, Request, build_opener

from .core.deck import Deck
from .core.livegame import LiveGame


class LiveHost(HTTPServer):
    """Admit connections serially in the host's accept order.

    Each admitted command validates, mutates and takes its reply snapshot before
    another command can run. Client clocks have no authority over this order.
    """
    def __init__(self, address, game):
        self.game = game
        self.tickets = {secrets.token_urlsafe(24): seat for seat in range(len(game.players))}
        super().__init__(address, LiveHandler)

    def get_request(self):
        connection, address = super().get_request()
        connection.settimeout(2)
        return connection, address


class LiveHandler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def send_json(self, status, result):
        body = json.dumps(result).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        if self.path != "/game":
            self.send_error(404)
            return
        ticket = self.headers.get("Authorization", "").removeprefix("Bearer ")
        seat = self.server.tickets.get(ticket)
        if seat is None:
            self.send_error(403)
            return
        game = self.server.game
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 1 <= length <= 4096:
                raise ValueError("Invalid request length.")
            args = json.loads(self.rfile.read(length))
            if not isinstance(args, list) or not args or not all(isinstance(arg, str) for arg in args):
                raise ValueError("Expected a command and its arguments.")
            game.execute(seat, args[0], args[1:])
            result = {"success": True}
        except ValueError as error:
            result = {"success": False, "message": str(error)}
        result["view"] = game.view(seat)
        self.send_json(200, result)


class LiveClient:
    def __init__(self, url, ticket):
        self.url = url.rstrip("/") + "/game"
        self.ticket = ticket
        self.opener = build_opener(ProxyHandler({}))

    def execute(self, *args):
        request = Request(self.url, json.dumps(args).encode("utf-8"), {
            "Authorization": "Bearer " + self.ticket,
            "Content-Type": "application/json",
        })
        with self.opener.open(request, timeout=4) as response:
            return json.load(response)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    host = modes.add_parser("host")
    host.add_argument("--bind", default="127.0.0.1")
    host.add_argument("--port", type=int, default=8765)
    host.add_argument("--deck", default=Path(__file__).resolve().parents[1] / "decks" / "demodeck.json")
    host.add_argument("--hand", type=int, default=5)
    host.add_argument("--slots", type=int, default=4)
    host.add_argument("names", nargs="+")
    for mode in ("cli", "gui"):
        client = modes.add_parser(mode)
        client.add_argument("url")
        client.add_argument("ticket")

    args = parser.parse_args(argv)
    try:
        if args.mode == "host":
            game = LiveGame(Deck(args.deck), args.names, args.hand, args.slots)
            with LiveHost((args.bind, args.port), game) as server:
                print(json.dumps({"port": server.server_port, "tickets": {
                    game.players[seat].name: ticket for ticket, seat in server.tickets.items()
                }}), flush=True)
                server.serve_forever()
        elif args.mode == "gui":
            import tkinter as tk
            from .ui.livegameui import LiveWindow
            root = tk.Tk()
            LiveWindow(root, LiveClient(args.url, args.ticket))
            root.mainloop()
        else:
            client = LiveClient(args.url, args.ticket)
            for line in sys.stdin:
                command = shlex.split(line)
                if command == ["quit"]:
                    break
                if command:
                    print(json.dumps(client.execute(*command)), flush=True)
    except KeyboardInterrupt:
        return 0
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
