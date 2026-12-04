"""Settings screen in Espresso-Copper Gaming Launcher aesthetic."""

from __future__ import annotations

from typing import Any, Callable

import customtkinter as ctk

from config.settings import THEMES, recommended_rest_minutes
from ui.fonts import body_font, display_font


class SettingsView(ctk.CTkScrollableFrame):
    """Full configuration screen styled in warm espresso & copper."""

    def __init__(
        self,
        master,
        theme: dict[str, str],
        settings: dict[str, Any],
        on_save: Callable[[dict[str, Any]], None],
        on_export_csv: Callable[[], None],
        on_reset_stats: Callable[[], None],
        on_run_simulation: Callable[[], None],
        **kwargs,
    ):
        super().__init__(master, fg_color=theme["bg"], **kwargs)
        self.theme = theme
        self._on_save = on_save
        self._theme_name_to_key = {v["name"]: k for k, v in THEMES.items()}
        self._theme_key_to_name = {k: v["name"] for k, v in THEMES.items()}
        self._field_labels: list[ctk.CTkLabel] = []
        self._entries: list[ctk.CTkEntry] = []
        self._switches: list[ctk.CTkSwitch] = []

        self.hdr_title = ctk.CTkLabel(
            self,
            text="Settings & Preferences",
            font=display_font(28),
            text_color=theme["text"],
            anchor="w",
        )
        self.hdr_title.pack(fill="x", pady=(0, 14))

        cols = ctk.CTkFrame(self, fg_color="transparent")
        cols.pack(fill="both", expand=True)
        cols.grid_columnconfigure((0, 1), weight=1)

        # Left Card: Timer & Sleep Schedule
        self.left_card = ctk.CTkFrame(
            cols,
            fg_color=theme["card"],
            border_color=theme["border"],
            border_width=1,
            corner_radius=20,
        )
        self.left_card.grid(row=0, column=0, sticky="nsew", padx=(0, 10), pady=(0, 12))

        self.lbl_left_hdr = ctk.CTkLabel(
            self.left_card,
            text="Timer & Sleep Schedule",
            font=display_font(20),
            text_color=theme["text"],
            anchor="w",
        )
        self.lbl_left_hdr.pack(fill="x", padx=20, pady=(18, 12))

        self.limit_mode = ctk.CTkSegmentedButton(
            self.left_card,
            values=["3 Hours", "4 Hours", "Custom"],
            selected_color=theme["primary"],
            selected_hover_color=theme["primary_hover"],
            unselected_color=theme["card_hover"],
            unselected_hover_color=theme["border"],
            text_color=theme["text"],
            font=body_font(11, "bold"),
            command=self._on_mode_change,
        )
        self.limit_mode.pack(fill="x", padx=20, pady=(0, 12))

        self.entry_custom_min = self._add_labeled_entry(self.left_card, "Custom usage limit (minutes)")
        self.entry_custom_min.bind("<KeyRelease>", lambda _e: self._sync_rest_quarter_from_custom())
        self.entry_warn_min = self._add_labeled_entry(self.left_card, "Warning duration before sleep (minutes)")
        self.entry_rest_min = self._add_labeled_entry(self.left_card, "Minimum rest duration (0–60 min, 1/4th of work)")
        self.entry_rest_min.bind("<FocusOut>", lambda _e: self._clamp_entry_range(self.entry_rest_min, 0, 60, 60))
        self.entry_snooze_min = self._add_labeled_entry(self.left_card, "Snooze duration (minutes)")
        self.entry_idle_sec = self._add_labeled_entry(self.left_card, "Inactivity threshold (seconds, default 60)")

        # Right Card: System, Notifications, Theme & Save
        self.right_card = ctk.CTkFrame(
            cols,
            fg_color=theme["card"],
            border_color=theme["border"],
            border_width=1,
            corner_radius=20,
        )
        self.right_card.grid(row=0, column=1, sticky="nsew", padx=(10, 0), pady=(0, 12))

        self.lbl_right_hdr = ctk.CTkLabel(
            self.right_card,
            text="System & Preferences",
            font=display_font(20),
            text_color=theme["text"],
            anchor="w",
        )
        self.lbl_right_hdr.pack(fill="x", padx=20, pady=(18, 10))

        self.sw_auto_sleep = self._add_switch(self.right_card, "Automatic Windows Sleep")
        self.sw_startup = self._add_switch(self.right_card, "Start with Windows")
        self.sw_tray = self._add_switch(self.right_card, "Minimize to System Tray on close")
        self.sw_notify = self._add_switch(self.right_card, "Enable Desktop Notifications")
        self.sw_sound = self._add_switch(self.right_card, "Enable Sound Cues")
        self.sw_dark = self._add_switch(self.right_card, "Dark Mode")

        self.lbl_theme_field = ctk.CTkLabel(
            self.right_card,
            text="Dashboard Theme",
            font=body_font(12),
            text_color=theme["muted"],
            anchor="w",
        )
        self.lbl_theme_field.pack(fill="x", padx=20, pady=(10, 4))

        self.theme_menu = ctk.CTkOptionMenu(
            self.right_card,
            values=list(self._theme_name_to_key.keys()),
            fg_color=theme["card_hover"],
            button_color=theme["primary"],
            button_hover_color=theme["primary_hover"],
            text_color=theme["text"],
            font=body_font(12, "bold"),
        )
        self.theme_menu.pack(fill="x", padx=20, pady=(0, 18))

        self.btn_save = ctk.CTkButton(
            self.right_card,
            text="Save Settings",
            height=42,
            corner_radius=14,
            fg_color=theme["primary"],
            hover_color=theme["primary_hover"],
            text_color="#1D130D",
            font=body_font(13, "bold"),
            command=self._save_clicked,
        )
        self.btn_save.pack(fill="x", padx=20, pady=(4, 18))

        # Bottom Data & Testing Bar
        self.tools_card = ctk.CTkFrame(
            self,
            fg_color=theme["card"],
            border_color=theme["border"],
            border_width=1,
            corner_radius=20,
        )
        self.tools_card.pack(fill="x", pady=(4, 10))

        t_inner = ctk.CTkFrame(self.tools_card, fg_color="transparent")
        t_inner.pack(fill="x", padx=20, pady=16)

        self.btn_export = ctk.CTkButton(
            t_inner,
            text="Export Data to CSV",
            height=34,
            corner_radius=12,
            fg_color=theme["secondary"],
            text_color="#1D130D",
            hover_color="#FFFFFF",
            font=body_font(12, "bold"),
            command=on_export_csv,
        )
        self.btn_export.pack(side="left", padx=(0, 10))

        self.btn_sim = ctk.CTkButton(
            t_inner,
            text="Run 4h + 30m Dev Simulation (Isolated)",
            height=34,
            corner_radius=12,
            fg_color=theme["card_hover"],
            hover_color=theme["border"],
            border_color=theme["primary"],
            border_width=1,
            text_color=theme["text"],
            font=body_font(11, "bold"),
            command=on_run_simulation,
        )
        self.btn_sim.pack(side="left", padx=(0, 10))

        self.btn_reset_all = ctk.CTkButton(
            t_inner,
            text="Reset All Statistics",
            height=34,
            corner_radius=12,
            fg_color="transparent",
            hover_color="#3B1F1B",
            border_color=theme["danger"],
            border_width=1,
            text_color=theme["danger"],
            font=body_font(11, "bold"),
            command=on_reset_stats,
        )
        self.btn_reset_all.pack(side="right")

        self.load_from_settings(settings)

    def _add_labeled_entry(self, parent, label: str) -> ctk.CTkEntry:
        lbl = ctk.CTkLabel(
            parent,
            text=label,
            font=body_font(11),
            text_color=self.theme["muted"],
            anchor="w",
        )
        lbl.pack(fill="x", padx=20, pady=(4, 3))
        self._field_labels.append(lbl)
        ent = ctk.CTkEntry(
            parent,
            fg_color=self.theme["card_hover"],
            border_color=self.theme["border"],
            text_color=self.theme["text"],
            font=body_font(12, "bold"),
            height=34,
            corner_radius=10,
        )
        ent.pack(fill="x", padx=20, pady=(0, 8))
        self._entries.append(ent)
        return ent

    def _add_switch(self, parent, label: str) -> ctk.CTkSwitch:
        sw = ctk.CTkSwitch(
            parent,
            text=label,
            progress_color=self.theme["primary"],
            button_color=self.theme["secondary"],
            fg_color=self.theme["card_hover"],
            text_color=self.theme["text"],
            font=body_font(12),
        )
        sw.pack(anchor="w", padx=20, pady=6)
        self._switches.append(sw)
        return sw

    def _on_mode_change(self, choice: str) -> None:
        if choice == "3 Hours":
            self._set_entry(self.entry_custom_min, "180", disabled=True)
            self._set_entry(self.entry_rest_min, str(recommended_rest_minutes(180)))
        elif choice == "4 Hours":
            self._set_entry(self.entry_custom_min, "240", disabled=True)
            self._set_entry(self.entry_rest_min, str(recommended_rest_minutes(240)))
        else:
            self.entry_custom_min.configure(state="normal")
            self._sync_rest_quarter_from_custom()

    def _sync_rest_quarter_from_custom(self) -> None:
        try:
            lim = max(1, min(720, int(self.entry_custom_min.get().strip())))
        except ValueError:
            return
        self._set_entry(self.entry_rest_min, str(recommended_rest_minutes(lim)))

    @staticmethod
    def _clamp_entry_range(entry: ctk.CTkEntry, minimum: int, maximum: int, default: int) -> None:
        raw = entry.get().strip()
        try:
            val = max(minimum, min(maximum, int(raw)))
        except ValueError:
            val = default
        entry.delete(0, "end")
        entry.insert(0, str(val))

    @staticmethod
    def _set_entry(entry: ctk.CTkEntry, val: str, disabled: bool = False) -> None:
        entry.configure(state="normal")
        entry.delete(0, "end")
        entry.insert(0, val)
        if disabled:
            entry.configure(state="disabled")

    def load_from_settings(self, s: dict[str, Any]) -> None:
        lim = int(s["limit_minutes"])
        if lim == 180:
            self.limit_mode.set("3 Hours")
            self._set_entry(self.entry_custom_min, "180", disabled=True)
        elif lim == 240:
            self.limit_mode.set("4 Hours")
            self._set_entry(self.entry_custom_min, "240", disabled=True)
        else:
            self.limit_mode.set("Custom")
            self._set_entry(self.entry_custom_min, str(lim), disabled=False)

        self._set_entry(self.entry_warn_min, str(s["warning_minutes"]))
        self._set_entry(self.entry_rest_min, str(s["rest_minutes"]))
        self._set_entry(self.entry_snooze_min, str(s["snooze_minutes"]))
        self._set_entry(self.entry_idle_sec, str(s["inactivity_threshold_seconds"]))

        for sw, key in (
            (self.sw_auto_sleep, "auto_sleep_enabled"),
            (self.sw_startup, "start_with_windows"),
            (self.sw_tray, "minimize_to_tray"),
            (self.sw_notify, "notifications_enabled"),
            (self.sw_sound, "sound_enabled"),
            (self.sw_dark, "dark_mode"),
        ):
            if s.get(key):
                sw.select()
            else:
                sw.deselect()

        t_name = self._theme_key_to_name.get(s.get("active_theme", "espresso_copper"), "Espresso Copper")
        self.theme_menu.set(t_name)

    def _save_clicked(self) -> None:
        mode = self.limit_mode.get()
        if mode == "3 Hours":
            limit_val = 180
        elif mode == "4 Hours":
            limit_val = 240
        else:
            try:
                limit_val = int(self.entry_custom_min.get().strip())
            except ValueError:
                limit_val = 240

        def _parse_int(ent: ctk.CTkEntry, default: int) -> int:
            try:
                return int(ent.get().strip())
            except ValueError:
                return default

        new_settings = {
            "limit_minutes": limit_val,
            "warning_minutes": _parse_int(self.entry_warn_min, 5),
            "rest_minutes": max(0, min(60, _parse_int(self.entry_rest_min, 30))),
            "snooze_minutes": _parse_int(self.entry_snooze_min, 15),
            "inactivity_threshold_seconds": _parse_int(self.entry_idle_sec, 60),
            "auto_sleep_enabled": bool(self.sw_auto_sleep.get()),
            "start_with_windows": bool(self.sw_startup.get()),
            "minimize_to_tray": bool(self.sw_tray.get()),
            "notifications_enabled": bool(self.sw_notify.get()),
            "sound_enabled": bool(self.sw_sound.get()),
            "dark_mode": bool(self.sw_dark.get()),
            "active_theme": self._theme_name_to_key.get(self.theme_menu.get(), "espresso_copper"),
        }
        self._on_save(new_settings)

    def apply_theme(self, theme: dict[str, str]) -> None:
        self.theme = theme
        self.configure(fg_color=theme["bg"])
        self.hdr_title.configure(text_color=theme["text"])
        self.lbl_left_hdr.configure(text_color=theme["text"])
        self.lbl_right_hdr.configure(text_color=theme["text"])
        self.lbl_theme_field.configure(text_color=theme["muted"])
        for c in (self.left_card, self.right_card, self.tools_card):
            c.configure(fg_color=theme["card"], border_color=theme["border"])
        for lbl in self._field_labels:
            lbl.configure(text_color=theme["muted"])
        for ent in self._entries:
            ent.configure(fg_color=theme["card_hover"], border_color=theme["border"], text_color=theme["text"])
        for sw in self._switches:
            sw.configure(
                progress_color=theme["primary"],
                button_color=theme["secondary"],
                fg_color=theme["card_hover"],
                text_color=theme["text"],
            )
        self.btn_save.configure(fg_color=theme["primary"], hover_color=theme["primary_hover"], text_color=theme["bg_secondary"])
        self.limit_mode.configure(
            selected_color=theme["primary"],
            selected_hover_color=theme["primary_hover"],
            unselected_color=theme["card_hover"],
            unselected_hover_color=theme["border"],
            text_color=theme["text"],
        )
        self.theme_menu.configure(
            fg_color=theme["card_hover"],
            button_color=theme["primary"],
            button_hover_color=theme["primary_hover"],
            text_color=theme["text"],
        )
        self.btn_export.configure(fg_color=theme["secondary"], text_color=theme["bg_secondary"])
        self.btn_sim.configure(fg_color=theme["card_hover"], hover_color=theme["border"], border_color=theme["primary"], text_color=theme["text"])
        self.btn_reset_all.configure(border_color=theme["danger"], text_color=theme["danger"])
