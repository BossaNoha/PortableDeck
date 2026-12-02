"""Choose fixed-count deal recipients without exposing their card identities."""
import tkinter as tk
from tkinter import messagebox

from ..core.actionavailability import ActionContext, action_availability
from ..core.selectionsnapshot import build_selection_snapshot
from ..core.sessionstatus import build_session_status


class DealRecipientsUI:
    def __init__(self, gui):
        self.gui = gui
        self.window = None

    def close(self):
        if self.window is not None and self.window.winfo_exists():
            self.window.destroy()
        self.window = None

    def show(self):
        self.close()
        gui = self.gui
        self.parameters = gui.draw_source_parameters()
        source = self.parameters.get('draw_pile_id', 'main')
        available = action_availability(gui.game, 'deal_cards', ActionContext(draw_pile_id=source))
        if not available.allowed:
            messagebox.showwarning('Cannot deal cards', available.reason, parent=gui.root)
            return
        self.snapshot = build_selection_snapshot(gui.game)
        self.status = build_session_status(gui.game)
        window = self.window = tk.Toplevel(gui.root)
        window.title('Deal to selected players')
        window.transient(gui.root)
        window.protocol('WM_DELETE_WINDOW', self.close)
        window.bind('<Escape>', lambda _: self.close())
        body = tk.Frame(window, padx=12, pady=12)
        body.pack(fill='both', expand=True)
        source_name = next(p.name for p in self.status.draw_piles if p.id == source)
        tk.Label(body, text=f'Source: {source_name}', wraplength=420).grid(row=0, column=0, columnspan=2, sticky='w')
        tk.Label(body, text='Cards per selected player:').grid(row=1, column=0, sticky='w')
        self.count = tk.StringVar(value='1')
        tk.Entry(body, textvariable=self.count, width=8).grid(row=1, column=1)
        self.recipients = {}
        self.player_counts = {}
        row = 2
        if gui.game.allow_individual_deal_counts:
            tk.Label(body, text="Blank counts use the common number; zero adds no cards.",
                     wraplength=420, justify="left").grid(row=row, column=0, columnspan=2, pady=8)
            row += 1
        for player in self.status.players:
            if not player.active:
                continue
            chosen = self.recipients[player.index] = tk.BooleanVar(value=True)
            tk.Checkbutton(body, text=player.name, variable=chosen).grid(row=row, column=0, sticky='w')
            if gui.game.allow_individual_deal_counts:
                value = self.player_counts[player.index] = tk.StringVar()
                tk.Entry(body, textvariable=value, width=8).grid(row=row, column=1)
            row += 1
        tk.Button(body, text='Deal', command=self.submit).grid(row=row, column=1, pady=(12, 0))
        tk.Button(body, text='Cancel', command=self.close).grid(row=row, column=0, pady=(12, 0), sticky='w')
        window.grab_set()

    def submit(self):
        gui = self.gui
        current = build_selection_snapshot(gui.game)
        fresh = build_session_status(gui.game)
        active = lambda status: tuple(p.index for p in status.players if p.active)
        if ((current.session, current.owner) != (self.snapshot.session, self.snapshot.owner)
                or active(fresh) != active(self.status) or fresh.turn_direction != self.status.turn_direction):
            self.close()
            messagebox.showwarning('Players changed', 'Reopen the deal dialog for the current active players.', parent=gui.root)
            return
        try:
            count = int(self.count.get())
        except ValueError:
            messagebox.showwarning('Invalid count', 'Choose a positive whole number of cards per player.', parent=self.window)
            return
        recipients = [owner for owner, selected in self.recipients.items() if selected.get()]
        quantities = {}
        if getattr(self, 'player_counts', {}):
            counts = [None] * len(fresh.players)
            try:
                for owner in recipients:
                    value = self.player_counts[owner].get()
                    counts[owner] = int(value) if value.strip() else None
            except ValueError:
                messagebox.showwarning('Invalid counts', 'Use whole numbers or leave individual counts blank.', parent=self.window)
                return
            quantities['player_counts'] = counts
        result = gui.run_action(lambda: gui.session.execute('deal_cards', count=count,
                                recipients=recipients, **quantities, **self.parameters))
        if result.success:
            self.close()
        else:
            messagebox.showwarning('Cannot deal cards', result.message, parent=self.window)
        return result
