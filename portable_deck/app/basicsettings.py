"""Basic preferences for the current session."""
import tkinter as tk


class BasicSettingsPanel:
    def __init__(self, parent, settings):
        self.color_categories_var = tk.BooleanVar(value=settings.get("color_game_settings_categories", False))
        self.context_actions_var = tk.BooleanVar(value=settings.get("contextual_session_actions", False))
        self.show_log_var = tk.BooleanVar(value=settings.get("show_game_log", True))
        self.undo_var = tk.BooleanVar(value=bool(settings.get("enable_undo", False)))
        self.autosave_var = tk.BooleanVar(value=settings.get("autosave_enabled", True))
        self.count_var = tk.StringVar(value=str(settings.get("autosave_count", 5)))
        self.confirm_exit_var = tk.BooleanVar(value=settings.get("require_exit_confirmation", True))
        self.confirm_skip_var = tk.BooleanVar(value=settings.get("confirm_skip", False))
        self.confirm_turn_var = tk.BooleanVar(value=settings.get("confirm_next_turn", False))
        self.frame = parent
        self.saved_count = settings.get("autosave_count", 5)
        tk.Checkbutton(self.frame, text="Autosave", variable=self.autosave_var,
                       command=self.update_controls).grid(row=0, column=0, sticky="w")
        self.count_frame = tk.Frame(self.frame)
        self.count_frame.grid(row=1, column=0, sticky="w", padx=(22, 0))
        tk.Label(self.count_frame, text="Autosaves to keep:").pack(side="left")
        tk.Spinbox(self.count_frame, from_=1, to=1000, width=6,
                   textvariable=self.count_var).pack(side="left", padx=6)
        tk.Checkbutton(self.frame, text="Require exit confirmation",
                       variable=self.confirm_exit_var).grid(row=2, column=0, sticky="w")
        tk.Checkbutton(self.frame, text="Enable Undo", variable=self.undo_var).grid(
            row=3, column=0, sticky="w"
        )
        tk.Checkbutton(self.frame, text="Color enabled/disabled Game Settings categories",
                       variable=self.color_categories_var, wraplength=420, justify="left").grid(row=4, column=0, sticky="w")
        tk.Checkbutton(self.frame, text="Show game log", variable=self.show_log_var).grid(row=5, column=0, sticky="w")
        tk.Checkbutton(self.frame, text="Use contextual actions and session menus", variable=self.context_actions_var,
                       wraplength=420, justify="left").grid(row=6, column=0, sticky="w")
        tk.Checkbutton(self.frame, text="Hide cards until the next player confirms (hotseat)",
                       variable=self.confirm_turn_var, wraplength=420, justify="left").grid(row=7, column=0, sticky="w")
        tk.Checkbutton(self.frame, text="Confirm before skipping a player",
                       variable=self.confirm_skip_var, wraplength=420, justify="left").grid(row=8, column=0, sticky="w")
        self.update_controls()

    def update_controls(self):
        if self.autosave_var.get():
            self.count_frame.grid()
        else:
            self.count_frame.grid_remove()

    def values(self):
        try:
            count = int(self.count_var.get()) if self.autosave_var.get() else self.saved_count
        except ValueError:
            raise ValueError("Autosaves to keep must be between 1 and 1000.") from None
        if not 1 <= count <= 1000:
            raise ValueError("Autosaves to keep must be between 1 and 1000.")
        return {"contextual_session_actions": self.context_actions_var.get(), "show_game_log": self.show_log_var.get(), "color_game_settings_categories": self.color_categories_var.get(), "enable_undo": self.undo_var.get(), "autosave_enabled": self.autosave_var.get(), "autosave_count": count,
                "require_exit_confirmation": self.confirm_exit_var.get(), "confirm_next_turn": self.confirm_turn_var.get(), "confirm_skip": self.confirm_skip_var.get()}
