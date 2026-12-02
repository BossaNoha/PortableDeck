"""One modal form for common and per-player hand-size distribution targets."""
import tkinter as tk
from tkinter import messagebox

from ..core.actionavailability import ActionContext, action_availability
from ..core.selectionsnapshot import build_selection_snapshot
from ..core.sessionstatus import build_session_status


class DealTargetsUI:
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
        available = action_availability(gui.game, 'deal_to_hand_size', ActionContext(draw_pile_id=source))
        if not available.allowed:
            messagebox.showwarning('Cannot deal cards', available.reason, parent=gui.root)
            return
        self.snapshot = build_selection_snapshot(gui.game)
        self.status = build_session_status(gui.game)
        window = self.window = tk.Toplevel(gui.root)
        window.title('Deal to individual hand sizes')
        window.transient(gui.root)
        window.protocol('WM_DELETE_WINDOW', self.close)
        window.bind('<Escape>', lambda _: self.close())
        body = tk.Frame(window, padx=12, pady=12)
        body.pack(fill='both', expand=True)
        source_name = next(p.name for p in self.status.draw_piles if p.id == source)
        tk.Label(body, text=f'Source: {source_name}', wraplength=420).grid(row=0, column=0, columnspan=3, sticky='w')
        tk.Label(body, text='Common target:').grid(row=1, column=0, sticky='w')
        self.common = tk.StringVar(value=str(min(p.card_count for p in self.status.players if p.active) + 1))
        tk.Entry(body, textvariable=self.common, width=8).grid(row=1, column=2)
        tk.Label(body, text='Blank player targets inherit the common target. Zero adds no cards.',
                 wraplength=420, justify='left').grid(row=2, column=0, columnspan=3, pady=8)
        self.targets = {}
        row = 3
        for player in self.status.players:
            if not player.active:
                continue
            tk.Label(body, text=player.name).grid(row=row, column=0, sticky='w')
            tk.Label(body, text=f'{player.card_count} in hand').grid(row=row, column=1, padx=10)
            value = self.targets[player.index] = tk.StringVar()
            tk.Entry(body, textvariable=value, width=8).grid(row=row, column=2)
            row += 1
        tk.Button(body, text='Deal', command=self.submit).grid(row=row, column=2, pady=(12, 0))
        tk.Button(body, text='Cancel', command=self.close).grid(row=row, column=0, pady=(12, 0), sticky='w')
        window.grab_set()

    def submit(self):
        gui = self.gui
        current = build_selection_snapshot(gui.game)
        fresh = build_session_status(gui.game)
        counts = lambda value: tuple((p.index, p.active, p.card_count) for p in value.players)
        if ((current.session, current.owner) != (self.snapshot.session, self.snapshot.owner)
                or counts(fresh) != counts(self.status) or fresh.turn_direction != self.status.turn_direction):
            self.close()
            messagebox.showwarning('Players changed', 'Reopen the deal dialog for the current players and hands.', parent=gui.root)
            return
        try:
            target = int(self.common.get())
            targets = [None] * len(fresh.players)
            for owner, value in self.targets.items():
                targets[owner] = int(value.get()) if value.get().strip() else None
        except ValueError:
            messagebox.showwarning('Invalid targets', 'Use whole numbers or leave a player target blank.', parent=self.window)
            return
        result = gui.run_action(lambda: gui.session.execute('deal_to_hand_size', target_size=target,
                                player_targets=targets, **self.parameters))
        if result.success:
            self.close()
        else:
            messagebox.showwarning('Cannot deal cards', result.message, parent=self.window)
        return result
