"""Choose a count and personal-pile destination for a direct draw-pile transfer."""
import tkinter as tk
from tkinter import ttk, messagebox

from ..core.actionavailability import ActionContext, action_availability
from ..core.drawpiles import draw_pile_options
from ..core.drawpersonal import draw_personal_targets
from ..core.selectionsnapshot import build_selection_snapshot


class DrawPersonalUI:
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
        self.source = self.parameters.get('draw_pile_id', 'main')
        available = action_availability(gui.game, 'deal_draw_to_personal_pile', ActionContext(draw_pile_id=self.source))
        if not available.allowed:
            messagebox.showwarning('Cannot deal to personal pile', available.reason, parent=gui.root)
            return
        self.snapshot = build_selection_snapshot(gui.game)
        self.destinations = draw_personal_targets(gui.game)
        source = next(pile for pile in draw_pile_options(gui.game) if pile.id == self.source)
        window = self.window = tk.Toplevel(gui.root)
        window.title('Deal top draw cards to personal pile')
        window.transient(gui.root)
        window.protocol('WM_DELETE_WINDOW', self.close)
        window.bind('<Escape>', lambda _: self.close())
        body = tk.Frame(window, padx=12, pady=12)
        body.pack(fill='both', expand=True)
        tk.Label(body, text=f'Source: {source.name} ({source.card_count} cards)', wraplength=420).grid(
            row=0, column=0, columnspan=2, sticky='w')
        tk.Label(body, text='Number of top cards:').grid(row=1, column=0, sticky='w')
        self.count = tk.StringVar(value='1')
        tk.Spinbox(body, from_=1, to=source.card_count, textvariable=self.count, width=8).grid(row=1, column=1)
        tk.Label(body, text='Destination:').grid(row=2, column=0, sticky='w', pady=8)
        self.destination = ttk.Combobox(body, state='readonly', values=[p.name for p in self.destinations], width=30)
        self.destination.grid(row=2, column=1, pady=8)
        self.destination.current(0)
        tk.Label(body, text='Cards in personal table piles will be public.', wraplength=420).grid(
            row=3, column=0, columnspan=2, sticky='w')
        tk.Button(body, text='Deal', command=self.submit).grid(row=4, column=1, pady=(12, 0), sticky='e')
        tk.Button(body, text='Cancel', command=self.close).grid(row=4, column=0, pady=(12, 0), sticky='w')
        window.grab_set()

    def submit(self):
        gui = self.gui
        current = build_selection_snapshot(gui.game)
        if ((current.session, current.owner) != (self.snapshot.session, self.snapshot.owner)
                or draw_personal_targets(gui.game) != self.destinations):
            self.close()
            messagebox.showwarning('Turn or piles changed', 'Reopen the distribution dialog for the current player and piles.', parent=gui.root)
            return
        try:
            count = int(self.count.get())
        except ValueError:
            messagebox.showwarning('Invalid count', 'Choose a positive whole number of cards.', parent=self.window)
            return
        index = self.destination.current()
        if not 0 <= index < len(self.destinations):
            messagebox.showwarning('Choose a destination', 'Select an accessible personal pile.', parent=self.window)
            return
        target = self.destinations[index]
        result = gui.run_action(lambda: gui.session.execute('deal_draw_to_personal_pile', count=count,
            owner=target.owner, pile_index=target.pile_index, **self.parameters))
        if result.success:
            self.close()
        else:
            messagebox.showwarning('Cannot deal to personal pile', result.message, parent=self.window)
        return result
