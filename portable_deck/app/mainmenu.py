from dataclasses import replace
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog

from ..core.game import Game
from ..ui.guibase import GameGUI
from .basicsettings import BasicSettingsPanel
from .checkpoints import save_checkpoint
from .discardstorage import save_discard_pile
from .newgame import create_game
from .savemanager import SaveManager
from .seating import SeatingStore, assign_game_names, matching_names
from .seatingdialogs import PlayerMappingDialog, RosterDialog, SessionPicker
from .sessionbrowser import SessionBrowser
from .sessionstorage import load_game_with_origin, save_session
from .sessionview import TableViewState
from .settings import BASE_DIR, DISCARD_PATH, load_settings_result
from .settingspresets import PRESETS_DIR, load_preset, save_preset
from .settingswindow import SettingsWindow

SAVES_DIR = Path(BASE_DIR) / "saves"
LOAD_ERRORS = (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError)


class MainMenu:
    def __init__(self, root):
        self.root = root
        loaded = load_settings_result()
        self.defaults = loaded.settings
        self.seating = None
        self.store = SeatingStore(SAVES_DIR)
        self.migrate_discard_data()
        self.show_main_menu()
        if loaded.error:
            messagebox.showwarning(
                "Could not save settings",
                "The application is using settings in memory.\n\n" + loaded.error, parent=self.root,
            )

    def migrate_discard_data(self):
        legacy = Path(BASE_DIR) / "decks" / "discard.json"
        destination = Path(DISCARD_PATH)
        if legacy.is_file() and not destination.exists():
            try:
                destination.parent.mkdir(parents=True, exist_ok=True)
                legacy.replace(destination)
            except OSError:
                # The legacy file remains available when the move fails.
                pass

    @property
    def settings(self):
        return self.seating.game_settings() if self.seating else self.defaults

    @property
    def game_directory(self):
        return self.store.folder(self.seating) / "games"

    @property
    def latest_game(self):
        return self.game_directory / "last_session.json"

    def error(self, title, error):
        messagebox.showerror(title, str(error), parent=self.root)

    def clear_window(self):
        for widget in self.root.winfo_children():
            widget.destroy()

    def show_menu(self, title, items, on_close, subtitle=""):
        self.clear_window()
        self.root.title("Portable Deck")
        self.root.minsize(1, 1)
        self.root.protocol("WM_DELETE_WINDOW", on_close)
        frame = tk.Frame(self.root, padx=32, pady=28)
        frame.pack()
        tk.Label(frame, text=title, wraplength=420,
                 font=("TkDefaultFont", 20, "bold")).pack(pady=(0, 12))
        if subtitle:
            tk.Label(frame, text=subtitle, wraplength=420, justify="center").pack(pady=(0, 10))
        for label, command, enabled in items:
            tk.Button(frame, text=label, width=24, command=command,
                      state="normal" if enabled else "disabled").pack(pady=5)
        self.root.update_idletasks()
        width, height = frame.winfo_reqwidth(), frame.winfo_reqheight()
        self.root.minsize(width, height)
        self.root.geometry(f"{width}x{height}")

    def show_main_menu(self):
        self.seating = None
        self.show_menu("Portable Deck", [
            ("New session", self.new_session, True),
            ("Load session", self.load_session, True),
            ("Presets", self.show_presets, True),
            ("Resume last session", self.resume_session, self.store.last.is_file()),
            ("Quit", self.quit_app, True),
        ], self.quit_app)

    def show_session_menu(self):
        self.show_menu(self.seating.name, [
            ("Start new game", self.play, True),
            ("Load game", self.load_game, True),
            ("Game settings", self.show_settings, True),
            ("Basic settings", self.show_basic_settings, True),
            ("Load preset", self.load_session_preset, True),
            ("Manage session", self.manage_session, True),
            ("Resume game", self.resume_game, self.latest_game.is_file()),
            ("Quit session", self.show_main_menu, True),
        ], self.show_main_menu, ", ".join(self.seating.players))

    def show_presets(self):
        self.show_menu("Presets", [
            ("Load preset", self.edit_preset, True),
            ("New preset", self.new_preset, True),
            ("Back", self.show_main_menu, True),
        ], self.show_main_menu)

    def quit_app(self):
        if self.settings.get("require_exit_confirmation", True) and not messagebox.askyesno(
            "Quit Portable Deck?", "Close the application?", parent=self.root
        ):
            return
        self.root.destroy()

    def open_session(self, seating, *, persist=False):
        if persist:
            self.store.save(seating)
        self.store.remember(seating)
        self.seating = seating
        self.show_session_menu()

    def new_session(self):
        count = simpledialog.askinteger("New session", "Number of players",
                                        initialvalue=self.defaults["num_players"],
                                        minvalue=1, maxvalue=20, parent=self.root)
        if count is None:
            return
        seating = RosterDialog(self.root, self.defaults, count=count).result
        if seating is not None:
            try:
                self.open_session(seating, persist=True)
            except OSError as error:
                self.error("Could not save session", error)

    def session_choices(self):
        return [(f"{seating.name} ({', '.join(seating.players)})", path)
                for seating, path in self.store.entries()]

    def load_session(self):
        try:
            path = SessionPicker(self.root, self.session_choices(), browse_dir=self.store.root).result
            if path:
                seating = self.store.load(path)
                canonical = self.store.folder(seating) / "session.json"
                if Path(path).resolve() != canonical.resolve() and canonical.exists():
                    raise ValueError("This session already exists. Select it from the session list.")
                self.open_session(seating, persist=Path(path).resolve() != canonical.resolve())
        except LOAD_ERRORS as error:
            self.error("Could not load session", error)

    def resume_session(self):
        try:
            self.open_session(self.store.resume())
        except LOAD_ERRORS as error:
            self.error("Could not resume session", error)

    def update_session(self, seating):
        try:
            self.store.save(seating)
        except OSError as error:
            self.error("Could not save session", error)
            return
        self.seating = seating
        self.show_session_menu()

    def manage_session(self):
        seating = RosterDialog(self.root, self.settings, seating=self.seating).result
        if seating is not None:
            self.update_session(seating)

    def show_settings(self):
        SettingsWindow(self, self.settings, self.apply_settings, self.show_session_menu,
                       session=self.seating, rules=self.seating.rules).show_settings()

    def show_basic_settings(self):
        self.clear_window()
        self.root.minsize(1, 1)
        self.root.geometry("")
        self.root.protocol("WM_DELETE_WINDOW", self.show_session_menu)
        frame = tk.Frame(self.root, padx=24, pady=20)
        frame.pack()
        tk.Label(frame, text="Basic settings", font=("TkDefaultFont", 16, "bold")).pack(pady=(0, 12))
        controls = tk.Frame(frame)
        controls.pack(anchor="w")
        panel = BasicSettingsPanel(controls, self.settings)

        def apply():
            try:
                values = panel.values()
            except ValueError as error:
                self.error("Invalid basic settings", error)
                return
            self.update_session(replace(self.seating, settings={**self.settings, **values}))

        buttons = tk.Frame(frame)
        buttons.pack(anchor="e", pady=(14, 0))
        tk.Button(buttons, text="Back", command=self.show_session_menu).pack(side="left", padx=5)
        tk.Button(buttons, text="Apply", command=apply).pack(side="left", padx=5)

    def apply_settings(self, settings, rules):
        self.update_session(replace(self.seating, settings=settings, rules=rules))

    def choose_preset(self):
        path = filedialog.askopenfilename(title="Load preset", initialdir=PRESETS_DIR,
                                         filetypes=(("Presets", "*.json"),), parent=self.root)
        if not path:
            return None
        try:
            preset = load_preset(path, self.settings, use_saved_count=True,
                                 session_players=self.seating.players if self.seating else None)
        except LOAD_ERRORS as error:
            self.error("Could not load preset", error)
            return None
        if preset.notices:
            messagebox.showwarning("Preset compatibility", "\n\n".join(preset.notices), parent=self.root)
        return preset

    def load_session_preset(self):
        preset = self.choose_preset()
        if preset is not None:
            self.apply_settings(preset.settings, preset.rules)

    def edit_preset(self):
        preset = self.choose_preset()
        if preset is not None:
            SettingsWindow(self, preset.settings, self.save_preset, self.show_presets,
                           rules=preset.rules, player_range=preset.player_range).show_settings()

    def new_preset(self):
        SettingsWindow(self, self.defaults, self.save_preset, self.show_presets).show_settings()

    def save_preset(self, settings, rules, *, player_range=None):
        try:
            Path(PRESETS_DIR).mkdir(parents=True, exist_ok=True)
            path = filedialog.asksaveasfilename(title="Save preset", initialdir=PRESETS_DIR,
                                               initialfile=settings["configuration_name"] + ".json",
                                               defaultextension=".json",
                                               filetypes=(("Presets", "*.json"),), parent=self.root)
            if path:
                save_preset(path, settings, rules=rules, player_range=player_range)
                self.show_presets()
        except LOAD_ERRORS as error:
            self.error("Could not save preset", error)

    def play(self):
        try:
            game = create_game(self.seating.new_game_settings())
            if self.seating.rules:
                game.configuration_info["written_rules"] = self.seating.rules
            self.enter_game(game)
        except LOAD_ERRORS as error:
            self.error("Could not start game", error)

    def load_game(self):
        try:
            entries = [(seating.name + " (" + ", ".join(seating.players) + ")",
                        path.parent / "games") for seating, path in self.store.entries()
                       if seating.id != self.seating.id]
            choices = [(self.seating.name + " (current session)", self.game_directory),
                       *entries, ("Older game saves", SAVES_DIR)]
            directory = SessionPicker(self.root, choices, title="Choose game library").result
            if directory is not None:
                path = SessionBrowser(self.root, directory).show()
                if path:
                    self.open_saved_game(path)
        except LOAD_ERRORS as error:
            self.error("Could not load game", error)

    def resume_game(self):
        try:
            self.open_saved_game(self.latest_game, resume=True)
        except LOAD_ERRORS as error:
            self.error("Could not resume game", error)

    def open_saved_game(self, path, *, resume=False):
        game, table_view, origin = load_game_with_origin(Game, path)
        names = matching_names(game, self.seating)
        if origin != self.seating.id:
            if resume:
                raise ValueError("The latest game does not belong to this session.")
            if not messagebox.askyesno(
                "Game from another session",
                "This game comes from another session or an older save. Load it into this session?",
                parent=self.root,
            ):
                return
            # A subsequent save writes a new copy within the active session.
            game.named_save_path = None
        seating = self.seating
        if names is None or (not resume and len(game.players) != len(seating.players)):
            assignment = PlayerMappingDialog(self.root, game, seating).result
            if assignment is None:
                return
            seating, names = assignment
        assign_game_names(game, seating, names)
        if seating != self.seating:
            self.store.save(seating)
            self.seating = seating
            self.show_session_menu()
        self.enter_game(game, table_view)

    def enter_game(self, game, table_view=None):
        manager = SaveManager(self.root, self.game_directory, self.seating.id)
        manager.table_view = table_view if table_view is not None else TableViewState()
        # Establish the current game's resume point before leaving the menu.
        error = self.write_latest(game, manager, force=True)
        if error:
            raise OSError(error)
        self.save_manager = manager
        self.clear_window()
        settings = self.settings
        GameGUI(
            self.root, game, table_view=manager.table_view,
            on_save=self.save_game, on_save_as=self.save_game_as,
            on_exit_menu=self.exit_to_menu, on_exit_desktop=self.exit_to_desktop,
            on_restart=self.restart_game, on_checkpoint=self.checkpoint_game,
            require_exit_confirmation=settings.get("require_exit_confirmation", True),
            confirm_next_turn=settings.get("confirm_next_turn", False),
            confirm_skip=settings.get("confirm_skip", False),
            contextual_session_actions=settings.get("contextual_session_actions", False),
            show_game_log=settings.get("show_game_log", True), exit_menu_label="Exit to Session Menu",
        )

    def write_latest(self, game, manager, *, force=False):
        settings = self.settings
        if settings.get("autosave_enabled", True):
            return save_checkpoint(game, self.latest_game, count=settings.get("autosave_count", 5),
                                   client_state=manager.client_state())
        if force:
            try:
                save_session(game, self.latest_game, client_state=manager.client_state())
            except (OSError, TypeError, ValueError) as error:
                return str(error)
        return None

    def checkpoint_game(self, game):
        return self.write_latest(game, self.save_manager)

    def save_game(self, game):
        return self.finish_save(game, self.save_manager.save_session(game))

    def save_game_as(self, game):
        return self.finish_save(game, self.save_manager.save_session_as(game))

    def finish_save(self, game, saved):
        if not saved:
            return False
        error = self.write_latest(game, self.save_manager, force=True)
        if error:
            self.error("Could not update resume game", error)
        return True

    def restart_game(self, game, keep_scores):
        try:
            self.enter_game(game.restart(keep_scores=keep_scores))
        except LOAD_ERRORS as error:
            self.error("Could not restart game", error)

    def exit_to_menu(self, game, should_save):
        if should_save and not self.save_game(game):
            return
        self.show_session_menu()

    def exit_to_desktop(self, game, should_save):
        if should_save and not self.save_game(game):
            return
        if game.enable_discard_pile and self.settings["save_discard_on_exit"]:
            try:
                save_discard_pile(game, DISCARD_PATH)
            except OSError as error:
                self.error("Could not save discard pile", error)
        self.root.destroy()


def start_menu():
    root = tk.Tk()
    MainMenu(root)
    from .welcome import show_first_run_intro
    root.after(100, lambda: show_first_run_intro(root))
    root.mainloop()
