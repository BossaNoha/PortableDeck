"""Per-player, per-pile access and ordering preferences."""
import json
import tkinter as tk
from tkinter import messagebox, simpledialog
from tkinter import ttk
from ..ui.contentscrollarea import ContentScrollArea


class PersonalPileSettings:
    def __init__(self, parent, settings, players_var, fit_window, player_name=None):
        self.player_name = player_name or (lambda owner: (
            settings["player_names"][owner] if settings.get("use_custom_player_names")
            and owner < len(settings.get("player_names", [])) else f"Player {owner + 1}"
        ))
        self.settings = settings
        self.parent = parent
        self.players_var = players_var
        self.fit_window = fit_window
        legacy_count = settings.get("personal_discard_pile_count", 0)
        self.discard_cards_var = tk.BooleanVar(value=settings.get("allow_discard_personal_cards", False))
        self.discard_whole_var = tk.BooleanVar(value=settings.get("allow_discard_whole_personal_pile", False))
        self.take_cards_var = tk.BooleanVar(value=settings.get("allow_take_personal_cards", False))
        self.take_whole_var = tk.BooleanVar(value=settings.get("allow_take_whole_personal_pile", False))
        self.transfer_cards_var = tk.BooleanVar(value=settings.get("allow_transfer_personal_cards", False))
        self.transfer_var = tk.BooleanVar(value=settings.get("allow_transfer_personal_piles", False))
        self.enabled_var = tk.BooleanVar(value=settings.get("enable_personal_piles", legacy_count > 0))
        self.count_var = tk.StringVar(value=str(settings.get("personal_pile_count", legacy_count or 1)))
        self.team_access_var = tk.BooleanVar(value=settings.get("enable_team_pile_access", False))
        self.dealer_access_var = tk.BooleanVar(value=settings.get("enable_dealer_pile_access", False))
        self.saved = settings.get("personal_pile_settings", [])
        self.unequal_var = tk.BooleanVar(value=settings.get("unequal_personal_piles", False))
        self.saved_counts = settings.get("personal_pile_counts", [])
        self.owner_count_vars = []
        self.owner_labels = []
        self.syncing_counts = False
        self.rows = {}
        self.cache = {}
        self.initial_enabled = tk.BooleanVar(value=settings.get("enable_initial_personal_piles", False))
        self.initial_cache = {(entry["owner"], entry["pile"]): (str(entry["count"]), entry["source"])
                              for entry in settings.get("initial_personal_piles", [])}
        self.source_options = lambda owner: ["main"]
        tk.Checkbutton(parent, text="Enable personal piles", variable=self.enabled_var,
                       command=self.update_states).pack(anchor="w")
        self.options = tk.Frame(parent)
        self.options.pack(fill="x")
        tk.Checkbutton(self.options, text="Allow discarding selected personal-pile cards", variable=self.discard_cards_var, wraplength=320, justify="left").pack(anchor="w")
        tk.Checkbutton(self.options, text="Allow discarding whole personal piles", variable=self.discard_whole_var, wraplength=320, justify="left").pack(anchor="w")
        tk.Checkbutton(self.options, text="Allow taking selected personal-pile cards into hand", variable=self.take_cards_var, wraplength=320, justify="left").pack(anchor="w")
        tk.Checkbutton(self.options, text="Allow taking whole personal piles into hand", variable=self.take_whole_var, wraplength=320, justify="left").pack(anchor="w")
        tk.Checkbutton(self.options, text="Allow transferring selected personal-pile cards", variable=self.transfer_cards_var, wraplength=320, justify="left").pack(anchor="w")
        tk.Checkbutton(self.options, text="Allow transferring whole personal piles", variable=self.transfer_var, wraplength=320, justify="left").pack(anchor="w")
        tk.Checkbutton(self.options, text="Unequal amount of personal piles",
                       variable=self.unequal_var, command=self.rebuild).pack(anchor="w")
        tk.Checkbutton(self.options, text="Fill personal piles at game start", variable=self.initial_enabled,
                       command=self.update_states).pack(anchor="w")
        count_row = tk.Frame(self.options)
        count_row.pack(anchor="w")
        tk.Label(count_row, text="Personal piles per player:").pack(side="left")
        self.shared_count = tk.Spinbox(count_row, from_=1, to=20, width=5, textvariable=self.count_var)
        self.shared_count.pack(side="left", padx=6)
        self.team_access_check = tk.Checkbutton(self.options, text="Enable team access to Team personal piles", variable=self.team_access_var, wraplength=320, justify="left")
        self.team_access_check.pack(anchor="w")
        self.dealer_access_check = tk.Checkbutton(self.options, text="Enable dealer access to personal piles", variable=self.dealer_access_var, wraplength=320, justify="left")
        self.dealer_access_check.pack(anchor="w")
        self.scroll_area = ContentScrollArea(self.options, fit_window=fit_window)
        self.scroll_area.pack(fill="both", expand=True)
        self.canvas = self.scroll_area.canvas
        self.contents = self.scroll_area.contents
        self.owner_counts_frame = tk.Frame(self.contents)
        self.owner_counts_frame.pack(fill="x")
        self.pile_contents = tk.Frame(self.contents)
        self.pile_contents.pack(fill="x")
        self.count_var.trace_add("write", self.rebuild)
        players_var.trace_add("write", self.rebuild)
        self.rebuild()

    def update_names(self):
        for owner, label in enumerate(self.owner_labels):
            label.configure(text=f"{self.player_name(owner)} — piles:")
        for (owner, pile), row in self.rows.items():
            row["frame"].configure(text=f"{self.player_name(owner)} — Pile {pile + 1}")

    def row_value(self, row):
        ordering = row["ordering"].get()
        return {**row["extra"], "name": row["name"].get(), "access": row["access"].get(), "visibility": row["visibility"].get(), "ordered": ordering != "Not ordered",
                "order_by": "size" if ordering == "Ordered by size" else "time",
                "new_card": row["new_card"].get(), "size_order": row["size_order"].get()}

    def sync_owner_counts(self, players, default_count):
        if len(self.owner_labels) == players:
            return
        self.syncing_counts = True
        for widget in self.owner_counts_frame.winfo_children():
            widget.destroy()
        self.owner_labels = []
        while len(self.owner_count_vars) < players:
            owner = len(self.owner_count_vars)
            value = self.saved_counts[owner] if owner < len(self.saved_counts) else default_count
            var = tk.StringVar(value=str(value))
            var.trace_add("write", self.rebuild)
            self.owner_count_vars.append(var)
        for owner in range(players):
            label = tk.Label(self.owner_counts_frame, text=f"{self.player_name(owner)} — piles:")
            label.grid(row=owner, column=0, sticky="w")
            self.owner_labels.append(label)
            tk.Spinbox(self.owner_counts_frame, from_=0, to=20, width=5,
                       textvariable=self.owner_count_vars[owner]).grid(row=owner, column=1, sticky="w", padx=6)

        self.syncing_counts = False

    def counts(self):
        count, players = int(self.count_var.get()), int(self.players_var.get())
        if not 1 <= count <= 20 or not 1 <= players <= 20:
            raise ValueError("Personal pile count must be between 1 and 20.")
        self.sync_owner_counts(players, count)
        counts = ([int(var.get()) for var in self.owner_count_vars[:players]]
                  if self.unequal_var.get() else [count] * players)
        if any(not 0 <= value <= 20 for value in counts):
            raise ValueError("Each player's pile count must be between 0 and 20.")
        return counts

    def rebuild(self, *_):
        if self.syncing_counts:
            return
        try:
            counts = self.counts()
        except ValueError:
            return
        self.cache.update({key: self.row_value(row) for key, row in self.rows.items()})
        self.initial_cache.update({key: (row["initial_count"].get(), row["initial_source"].get())
                                   for key, row in self.rows.items()})
        for widget in self.pile_contents.winfo_children():
            widget.destroy()
        self.rows = {}
        for owner, count in enumerate(counts):
            for pile in range(count):
                default = (self.saved[owner][pile] if owner < len(self.saved)
                           and pile < len(self.saved[owner]) else {})
                value = self.cache.get((owner, pile), default)
                frame = tk.LabelFrame(self.pile_contents, text=f"{self.player_name(owner)} — Pile {pile + 1}", padx=6, pady=4)
                frame.pack(fill="x", pady=3)
                row = {"extra": {key: value[key] for key in ("slots", "viewers") if key in value},
                       "name": tk.StringVar(value=value.get("name", "")),
                       "access": tk.StringVar(value=value.get("access", "owner")),
                       "visibility": tk.StringVar(value=value.get("visibility", "public")),
                       "ordering": tk.StringVar(value=("Ordered by size" if value.get("order_by") == "size"
                                                       else "Ordered by time") if value.get("ordered", False) else "Not ordered"),
                       "size_order": tk.StringVar(value=value.get("size_order", "up")),
                       "new_card": tk.StringVar(value=value.get("new_card", "top")), "frame": frame}
                self.rows[owner, pile] = row
                initial_count, initial_source = self.initial_cache.get((owner, pile), ("0", "main"))
                row["initial_count"] = tk.StringVar(value=initial_count)
                row["initial_source"] = tk.StringVar(value=initial_source)
                initial_group = tk.Frame(frame)
                tk.Label(initial_group, text="Starting cards:").pack(side="left")
                tk.Spinbox(initial_group, from_=0, to=100000, width=5, textvariable=row["initial_count"]).pack(side="left", padx=3)
                tk.Label(initial_group, text="From:").pack(side="left")
                choice = ttk.Combobox(initial_group, textvariable=row["initial_source"], width=14,
                                      values=self.source_options(owner))
                choice.configure(postcommand=lambda w=choice, o=owner: w.configure(values=self.source_options(o)))
                choice.pack(side="left", padx=3)
                row["initial_group"] = initial_group
                access_group = tk.Frame(frame)
                access_group.grid(row=0, column=0, sticky="w")
                tk.Label(access_group, text="Access:").pack(side="left")
                access = tk.OptionMenu(access_group, row["access"], "everyone", "team", "owner")
                access.pack(side="left")
                display = tk.StringVar()
                access.configure(textvariable=display)
                row.update(access_menu=access, access_display=display)
                row["access"].trace_add("write", lambda *_, r=row: self.refresh_access_label(r))
                from ..core.personalpiles import PILE_VISIBILITY
                visibility_group = tk.Frame(frame)
                tk.Label(visibility_group, text="Visibility:").pack(side="left")
                tk.OptionMenu(visibility_group, row["visibility"], *PILE_VISIBILITY).pack(side="left")
                row["visibility_group"] = visibility_group
                identity_group = tk.Frame(frame)
                tk.Label(identity_group, text="Zone name:").pack(side="left")
                tk.Entry(identity_group, textvariable=row["name"], width=14).pack(side="left")
                tk.Button(identity_group, text="Viewer and slot rules…",
                          command=lambda r=row: self.configure_slot_rules(r)).pack(side="left", padx=4)
                row["identity_group"] = identity_group
                ordering_group = tk.Frame(frame)
                ordering_group.grid(row=0, column=1, sticky="w", padx=(12, 0))
                tk.Label(ordering_group, text="Ordering:").pack(side="left")
                ordering = tk.OptionMenu(ordering_group, row["ordering"], "Not ordered", "Ordered by size",
                                         "Ordered by time", command=lambda _: self.update_states())
                ordering.pack(side="left")
                position = tk.Frame(frame)
                position.grid(row=2, column=0, sticky="w")
                tk.Label(position, text="New card:").pack(side="left")
                tk.OptionMenu(position, row["new_card"], "top", "bottom").pack(side="left")
                size_direction = tk.Frame(frame)
                tk.Label(size_direction, text="Size order:").pack(side="left")
                tk.OptionMenu(size_direction, row["size_order"], "up", "down").pack(side="left")
                row.update(position=position, size_direction=size_direction,
                           access_group=access_group, ordering_group=ordering_group)
                frame.bind("<Configure>", lambda event, r=row: self.arrange_controls(r))
        self.update_states()
        self.parent.after_idle(self.fit_window)

    def configure_slot_rules(self, row):
        value = simpledialog.askstring("Viewer and slot permissions",
            'Optional JSON keys: viewers (zero-based seats) and slots (bottom first).\n'
            '{"viewers":[1],"slots":[{"visibility":"hidden","access":"owner"}]}',
            initialvalue=json.dumps(row["extra"]), parent=self.parent)
        if value is None:
            return
        try:
            rules = json.loads(value)
            if not isinstance(rules, dict) or set(rules) - {"viewers", "slots"}:
                raise ValueError("Use a JSON object with optional viewers and slots keys.")
        except ValueError as error:
            messagebox.showwarning("Invalid zone rules", str(error), parent=self.parent)
            return
        row["extra"] = rules

    def arrange_controls(self, row):
        frame = row["frame"]
        if not frame.winfo_exists():
            return
        available = max(1, frame.winfo_width() - 16)
        groups = [row["identity_group"], row["access_group"], row["visibility_group"], row["ordering_group"]]
        if row["ordering"].get() == "Ordered by time":
            groups.append(row["position"])
        else:
            row["position"].grid_remove()
        if row["ordering"].get() == "Ordered by size":
            groups.append(row["size_direction"])
        else:
            row["size_direction"].grid_remove()
        if self.initial_enabled.get():
            groups.append(row["initial_group"])
        else:
            row["initial_group"].grid_remove()
        line, offset = 0, 0
        for group in groups:
            width = group.winfo_reqwidth()
            if offset and offset + width > available:
                line += 1
                offset = 0
            # Keep each row independent of the widths used on other rows.
            group.grid_configure(row=line, column=0, sticky="w", padx=(offset, 0))
            offset += width + 12

    def access_choices(self):
        roles = getattr(self, "roles", None)
        active = roles.enabled_var.get() if roles else self.settings.get("enable_roles_teams", False)
        teams = active and (roles.teams_var.get() if roles else self.settings.get("enable_teams", False))
        dealer = active and (roles.dealer_var.get() if roles else self.settings.get("enable_dealer", False))
        choices = [("none", "Nobody"), ("owner", "Owner only"), ("everyone", "Everyone"), ("everyone_but_owner", "Everyone but owner")]
        if teams:
            choices.extend((("team", "Team"), ("team_but_member", "Team but member")))
        if dealer:
            if teams:
                choices.append(("team_dealer", "Team + Dealer"))
            choices.extend((("dealer_only", "Dealer only"), ("owner_dealer", "Owner + Dealer")))
        return choices

    def refresh_access_label(self, row):
        labels = {"none": "Nobody", "owner": "Owner only", "everyone": "Everyone", "team": "Team",
                  "team_dealer": "Team + Dealer", "dealer_only": "Dealer only", "owner_dealer": "Owner + Dealer", "everyone_but_owner": "Everyone but owner",
                  "team_but_member": "Team but member"}
        row["access_display"].set(labels.get(row["access"].get(), "Owner only"))

    def update_states(self, *_):
        def enable(frame):
            for widget in frame.winfo_children():
                if "state" in widget.keys():
                    widget.configure(state="normal" if self.enabled_var.get() else "disabled")
                enable(widget)
        enable(self.options)
        if hasattr(self, "roles"):
            active = self.enabled_var.get() and self.roles.enabled_var.get()
            self.team_access_check.configure(state="normal" if active and self.roles.teams_var.get() else "disabled")
            self.dealer_access_check.configure(state="normal" if active and self.roles.dealer_var.get() else "disabled")
        self.shared_count.configure(state="normal" if self.enabled_var.get() and not self.unequal_var.get() else "disabled")
        if self.unequal_var.get():
            self.owner_counts_frame.pack(fill="x", before=self.pile_contents)
        else:
            self.owner_counts_frame.pack_forget()
        choices = self.access_choices()
        valid = {key for key, label in choices}
        for row in self.rows.values():
            menu = row["access_menu"]["menu"]
            menu.delete(0, "end")
            for key, label in choices:
                menu.add_command(label=label, command=lambda value=key, variable=row["access"]: variable.set(value))
            if row["access"].get() not in valid:
                row["access"].set("owner")
            self.refresh_access_label(row)
            self.arrange_controls(row)
        self.parent.after_idle(self.arrange_all_controls)
        self.scroll_area.schedule_resize()

    def arrange_all_controls(self):
        for row in self.rows.values():
            self.arrange_controls(row)

    def values(self):
        counts = self.counts()
        initial = []
        for (owner, pile), row in self.rows.items():
            count = int(row["initial_count"].get())
            if count < 0:
                raise ValueError("Starting personal pile counts must be nonnegative.")
            if count:
                initial.append(dict(owner=owner, pile=pile, count=count, source=row["initial_source"].get()))
        return {"enable_initial_personal_piles": self.initial_enabled.get(), "initial_personal_piles": initial,
                "allow_discard_whole_personal_pile": self.discard_whole_var.get(), "allow_discard_personal_cards": self.discard_cards_var.get(), "allow_take_whole_personal_pile": self.take_whole_var.get(), "allow_take_personal_cards": self.take_cards_var.get(), "allow_transfer_personal_piles": self.transfer_var.get(), "allow_transfer_personal_cards": self.transfer_cards_var.get(), "enable_team_pile_access": self.team_access_var.get(), "enable_dealer_pile_access": self.dealer_access_var.get(), "enable_personal_piles": self.enabled_var.get(), "personal_pile_count": int(self.count_var.get()),
                "unequal_personal_piles": self.unequal_var.get(),
                "personal_pile_counts": [int(var.get()) for var in self.owner_count_vars[:len(counts)]],
                "personal_pile_settings": [[self.row_value(self.rows[owner, pile])
                                            for pile in range(count)] for owner, count in enumerate(counts)]}
