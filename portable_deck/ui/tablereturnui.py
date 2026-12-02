"""Select public/hidden table slots and an accessible draw-pile destination."""
import tkinter as tk
from tkinter import ttk, messagebox

from ..core.actionavailability import ActionContext, action_availability
from ..core.drawpiles import draw_pile_options
from ..core.playerview import build_player_table_view
from ..core.selectionsnapshot import build_selection_snapshot


class TableReturnUI:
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
        source = getattr(gui, 'draw_pile_id', 'main')
        available = action_availability(gui.game, 'return_table_cards', ActionContext(draw_pile_id=source))
        if not available.allowed:
            messagebox.showwarning('Cannot return cards', available.reason, parent=gui.root)
            return
        self.snapshot = build_selection_snapshot(gui.game)
        self.slots = build_player_table_view(gui.game, self.snapshot.owner).cards
        self.destinations = draw_pile_options(gui.game)
        window = self.window = tk.Toplevel(gui.root)
        window.title('Return table cards to draw pile')
        window.transient(gui.root)
        window.protocol('WM_DELETE_WINDOW', self.close)
        window.bind('<Escape>', lambda _: self.close())
        body = tk.Frame(window, padx=12, pady=12)
        body.pack(fill='both', expand=True)
        tk.Label(body, text='Select one or more table cards (Ctrl/Shift). Hidden identities stay hidden.',
                 wraplength=460, justify='left').pack(anchor='w')
        self.cards = tk.Listbox(body, selectmode='extended', exportselection=False, width=54,
                               height=min(12, max(3, len(self.slots))))
        self.cards.pack(fill='both', expand=True, pady=8)
        for slot in self.slots:
            self.cards.insert('end', f"{slot.index + 1}. {slot.card if slot.card is not None else 'Hidden card'} at {slot.position}")
        tk.Label(body, text='Destination draw pile:').pack(anchor='w')
        self.destination = ttk.Combobox(body, state='readonly', values=[p.name for p in self.destinations], width=36)
        self.destination.pack(fill='x', pady=5)
        self.destination.current(next((i for i, p in enumerate(self.destinations) if p.id == source), 0))
        self.destination_end = tk.StringVar(value='top')
        tk.Radiobutton(body, text='Place on top', variable=self.destination_end, value='top').pack(anchor='w')
        tk.Radiobutton(body, text='Place at bottom', variable=self.destination_end, value='bottom').pack(anchor='w')
        buttons = tk.Frame(body)
        buttons.pack(fill='x', pady=(10, 0))
        tk.Button(buttons, text='Return cards', command=self.submit).pack(side='right')
        tk.Button(buttons, text='Cancel', command=self.close).pack(side='left')
        window.grab_set()

    def submit(self):
        gui = self.gui
        current = build_selection_snapshot(gui.game)
        if ((current.session, current.owner, current.table_revision)
                != (self.snapshot.session, self.snapshot.owner, self.snapshot.table_revision)):
            self.close()
            messagebox.showwarning('Table or turn changed', 'Reopen the table card selector for the current player.', parent=gui.root)
            return
        index = self.destination.current()
        if not 0 <= index < len(self.destinations):
            messagebox.showwarning('Choose a destination', 'Select an accessible draw pile.', parent=self.window)
            return
        indices = [self.slots[row].index for row in self.cards.curselection()]
        result = gui.run_action(lambda: gui.session.execute('return_table_cards', card_indices=indices,
            draw_pile_id=self.destinations[index].id, destination_end=self.destination_end.get(),
            expected_table_revision=self.snapshot.table_revision))
        if result.success:
            self.close()
        else:
            messagebox.showwarning('Cannot return cards', result.message, parent=self.window)
        return result
