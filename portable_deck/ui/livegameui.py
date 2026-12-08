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
        self.status.set(f"You: {view['player']} | Deck: {view['deck_count']} | {players}")
        if self.view is None or self.view["hand_version"] != view["hand_version"]:
            self.hand.selection_clear(0, "end")
        if self.view is None or self.view["slot_versions"] != view["slot_versions"]:
            self.table.selection_clear(0, "end")
        self.view = view
        self.update_list(self.hand, view["hand"])
        self.update_list(self.table, [f"{i}. {pile[-1] if pile else 'Empty'} ({len(pile)})"
                                      for i, pile in enumerate(view["slots"], 1)])
        self.update_list(self.log, view["log"])
        self.log.yview_moveto(1)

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
