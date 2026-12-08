"""Tk client for a single authenticated seat at a live table."""
from concurrent.futures import ThreadPoolExecutor
import tkinter as tk


class LiveWindow:
    def __init__(self, root, client):
        self.root = root
        self.client = client
        self.worker = ThreadPoolExecutor(max_workers=1)
        self.pending = None
        self.view = None
        self.timer = None
        root.title("Portable Deck - Live table")
        root.protocol("WM_DELETE_WINDOW", self.close)
        panel = tk.Frame(root, padx=16, pady=16)
        panel.pack(fill="both", expand=True)
        self.status = tk.StringVar()
        tk.Label(panel, textvariable=self.status, anchor="w").pack(fill="x")
        lists = tk.Frame(panel)
        lists.pack(fill="both", expand=True)
        self.hand = self.make_list(lists, "Your hand")
        self.table = self.make_list(lists, "Table slots")
        buttons = tk.Frame(panel)
        buttons.pack(fill="x")
        self.draw_button = tk.Button(buttons, text="Draw", command=lambda: self.send("draw"))
        self.draw_button.pack(side="left")
        self.play_button = tk.Button(buttons, text="Play", command=self.play)
        self.play_button.pack(side="left")
        self.claim_button = tk.Button(buttons, text="Claim", command=lambda: self.react("claim"))
        self.claim_button.pack(side="left")
        self.clock_controls = tk.Frame(panel)
        tk.Label(self.clock_controls, text="Seconds (optional)").pack(side="left")
        self.duration = tk.Entry(self.clock_controls, width=8)
        self.duration.pack(side="left")
        self.start_button = tk.Button(self.clock_controls, text="Start", command=self.start)
        self.start_button.pack(side="left")
        self.pause_button = tk.Button(self.clock_controls, text="Pause", command=lambda: self.send("pause"))
        self.pause_button.pack(side="left")
        self.resume_button = tk.Button(self.clock_controls, text="Resume", command=lambda: self.send("resume"))
        self.resume_button.pack(side="left")
        for label, verdict in (("Accept claim", "accept"), ("Reject claim", "reject")):
            tk.Button(self.clock_controls, text=label,
                      command=lambda choice=verdict: self.react("judge", choice)).pack(side="left")
        self.message = tk.StringVar()
        tk.Label(panel, textvariable=self.message, anchor="w").pack(fill="x")
        self.log = tk.Listbox(panel, height=8, width=70, takefocus=False)
        self.log.pack(fill="both", expand=True)
        self.send("show")
        self.tick()

    @staticmethod
    def make_list(parent, title):
        column = tk.Frame(parent)
        column.pack(side="left", fill="both", expand=True)
        tk.Label(column, text=title).pack(anchor="w")
        widget = tk.Listbox(column, exportselection=False)
        widget.pack(fill="both", expand=True)
        return widget

    @staticmethod
    def update_list(widget, rows):
        if widget.get(0, "end") == tuple(rows):
            return
        selection = widget.curselection()
        widget.delete(0, "end")
        if rows:
            widget.insert("end", *rows)
        if selection and selection[0] < len(rows):
            widget.selection_set(selection[0])

    def render(self, view):
        players = ", ".join(f"{p['name']} ({p['cards']})" for p in view["players"])
        timing = view["timing"]
        phase = timing["phase"]
        seconds = timing["seconds_left"]
        clock = phase if seconds is None else f"{phase} ({seconds}s left)"
        self.status.set(f"You: {view['player']} | Deck: {view['deck_count']} | {players} | {clock}")
        for button in (self.draw_button, self.play_button, self.claim_button):
            button.configure(state="normal" if phase == "running" else "disabled")
        if view["host"]:
            self.clock_controls.pack(before=self.log, fill="x")
            self.start_button.configure(state="normal" if phase in {"waiting", "expired"} else "disabled")
            self.pause_button.configure(state="normal" if phase == "running" else "disabled")
            self.resume_button.configure(state="normal" if phase == "paused" else "disabled")
        if self.view is None or self.view["hand_version"] != view["hand_version"]:
            self.hand.selection_clear(0, "end")
        if self.view is None or self.view["slot_versions"] != view["slot_versions"]:
            self.table.selection_clear(0, "end")
        self.view = view
        self.update_list(self.hand, view["hand"])
        slots = []
        for i, pile in enumerate(view["slots"], 1):
            claim = view["claims"].get(str(i))
            label = f"{i}. {pile[-1] if pile else 'Empty'} ({len(pile)})"
            if claim:
                label += f" | {claim['player']}: {claim['status']}"
            slots.append(label)
        self.update_list(self.table, slots)
        penalties = ", ".join(f"{name}: {count}" for name, count in view["penalties"].items())
        self.status.set(f"{self.status.get()} | Penalties: {penalties}")
        self.update_list(self.log, view["log"])
        self.log.yview_moveto(1)

    def start(self):
        duration = self.duration.get().strip()
        self.send("start", *([duration] if duration else []))

    def react(self, command, *args):
        slot = self.table.curselection()
        if not slot:
            self.message.set("Select a table slot.")
            return
        self.send(command, str(slot[0] + 1), str(self.view["slot_versions"][slot[0]]), *args)

    def play(self):
        card, slot = self.hand.curselection(), self.table.curselection()
        if not card or not slot:
            self.message.set("Select a card and a table slot.")
            return
        self.send("play", str(card[0] + 1), str(slot[0] + 1),
                  str(self.view["hand_version"]), str(self.view["slot_versions"][slot[0]]))

    def send(self, *args):
        # A player command may queue behind a refresh, but never behind another action.
        if self.pending is None:
            self.pending = (args[0], self.worker.submit(self.client.execute, *args))
        elif self.pending[0] == "show" and args[0] != "show":
            self.pending = (args[0], self.worker.submit(self.client.execute, *args))

    def tick(self):
        if self.pending is None:
            self.send("show")
        elif self.pending[1].done():
            command, future = self.pending
            self.pending = None
            try:
                result = future.result()
                self.render(result["view"])
                if command != "show" or not result["success"]:
                    self.message.set(result.get("message", ""))
            except (OSError, ValueError) as error:
                self.message.set(str(error))
        self.timer = self.root.after(125, self.tick)

    def close(self):
        self.root.after_cancel(self.timer)
        self.worker.shutdown(wait=False, cancel_futures=True)
        self.root.destroy()
