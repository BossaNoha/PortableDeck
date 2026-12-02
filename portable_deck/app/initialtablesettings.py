"""Controls for initial table cards, with an optional explicit position/facing layout."""
import tkinter as tk
from tkinter import ttk
from ..core.initialtable import parse_initial_table_layout


class InitialTableSettings:
    def __init__(self, parent, settings, fit_window):
        self.enabled = tk.BooleanVar(value=settings.get("enable_initial_table_cards", False))
        self.count = tk.StringVar(value=str(settings.get("initial_table_card_count", 0)))
        self.source = tk.StringVar(value=settings.get("initial_table_source", "main"))
        self.custom = tk.BooleanVar(value=settings.get("enable_initial_table_layout", False))
        self.custom_sources = tk.BooleanVar(value=settings.get("enable_initial_table_sources", False))
        self.source_options = lambda: ["main"]
        frame = tk.LabelFrame(parent, text="Initial table cards", padx=5, pady=4)
        frame.pack(fill="x", pady=4)
        self.body = tk.Frame(frame)
        def update():
            if self.enabled.get(): self.body.pack(fill="x")
            else: self.body.pack_forget()
            if self.custom.get(): self.layout_frame.grid(row=4, column=0, columnspan=2, sticky="ew")
            else: self.layout_frame.grid_remove()
            if self.custom_sources.get(): self.sources_frame.grid(row=6, column=0, columnspan=2, sticky="ew")
            else: self.sources_frame.grid_remove()
            self.choice.configure(state="disabled" if self.custom_sources.get() else "normal")
            fit_window()
        tk.Checkbutton(frame, text="Place cards at game start", variable=self.enabled,
                       command=update, wraplength=280, justify="left").pack(anchor="w")
        tk.Label(self.body, text="Count:").grid(row=0, column=0, sticky="w")
        tk.Spinbox(self.body, from_=0, to=100000, width=6, textvariable=self.count).grid(row=0, column=1, sticky="w")
        tk.Label(self.body, text="From shared pile:").grid(row=1, column=0, sticky="w")
        self.choice = ttk.Combobox(self.body, textvariable=self.source, values=["main"], width=17,
                                   postcommand=lambda: self.choice.configure(values=self.source_options()))
        self.choice.grid(row=1, column=1, sticky="w")
        tk.Label(self.body, text="After hands and personal piles. Default: face up, at automatic positions.",
                 wraplength=280, justify="left").grid(row=2, column=0, columnspan=2, sticky="w")
        def toggle_custom():
            if self.custom.get() and not self.layout_text.get("1.0", "end-1c").strip():
                try:
                    count = max(0, int(self.count.get()))
                except ValueError:
                    count = 0
                self.layout_text.insert("1.0", "\n".join(f"1 {index + 1} up" for index in range(count)))
            update()
        tk.Checkbutton(self.body, text="Custom positions and facing", variable=self.custom,
                       command=toggle_custom).grid(row=3, column=0, columnspan=2, sticky="w", pady=(6, 0))
        self.layout_frame = tk.Frame(self.body)
        tk.Label(self.layout_frame, text="One line per card, in draw order: row column up|down. Rows/columns start at 1. Example: 1 2 down",
                 wraplength=280, justify="left").pack(anchor="w")
        editor = tk.Frame(self.layout_frame)
        editor.pack(fill="x", pady=4)
        scroll = tk.Scrollbar(editor)
        scroll.pack(side="right", fill="y")
        self.layout_text = tk.Text(editor, width=26, height=5, wrap="none", yscrollcommand=scroll.set)
        self.layout_text.pack(side="left", fill="x", expand=True)
        scroll.configure(command=self.layout_text.yview)
        layout = settings.get("initial_table_layout", [])
        self.layout_text.insert("1.0", "\n".join(
            f"{entry['position'][0] + 1} {entry['position'][1] + 1} {'up' if entry['face_up'] else 'down'}"
            for entry in layout))
        def refresh_sources(*_):
            self.sources_hint.configure(text="Available shared sources: " + ", ".join(self.source_options()))
        def toggle_sources():
            if self.custom_sources.get() and not self.sources_text.get("1.0", "end-1c").strip():
                try:
                    count = max(0, int(self.count.get()))
                except ValueError:
                    count = 0
                self.sources_text.insert("1.0", "\n".join([self.source.get()] * count))
            refresh_sources()
            update()
        tk.Checkbutton(self.body, text="Custom source per card", variable=self.custom_sources,
                       command=toggle_sources).grid(row=5, column=0, columnspan=2, sticky="w", pady=(6, 0))
        self.sources_frame = tk.Frame(self.body)
        tk.Label(self.sources_frame, text="One shared source ID per line, in card order. Works with automatic or custom positions.",
                 wraplength=280, justify="left").pack(anchor="w")
        editor = tk.Frame(self.sources_frame)
        editor.pack(fill="x", pady=4)
        scroll = tk.Scrollbar(editor)
        scroll.pack(side="right", fill="y")
        self.sources_text = tk.Text(editor, width=26, height=5, wrap="none", yscrollcommand=scroll.set)
        self.sources_text.pack(side="left", fill="x", expand=True)
        scroll.configure(command=self.sources_text.yview)
        self.sources_text.insert("1.0", "\n".join(settings.get("initial_table_sources", [])))
        self.sources_hint = tk.Label(self.sources_frame, wraplength=280, justify="left")
        self.sources_hint.pack(anchor="w")
        self.sources_text.bind("<FocusIn>", refresh_sources)
        refresh_sources()
        update()

    def values(self):
        return {"enable_initial_table_cards": self.enabled.get(),
                "initial_table_card_count": int(self.count.get()), "initial_table_source": self.source.get(),
                "enable_initial_table_layout": self.custom.get(),
                "initial_table_layout": parse_initial_table_layout(self.layout_text.get("1.0", "end-1c")),
                "enable_initial_table_sources": self.custom_sources.get(),
                "initial_table_sources": [line.strip() for line in self.sources_text.get("1.0", "end-1c").splitlines()
                                          if line.strip()]}
