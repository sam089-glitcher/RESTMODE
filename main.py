"""RestMode V2 — Windows digital wellness, automatic sleep, and Espresso-Copper launcher."""

from __future__ import annotations

import atexit
import logging
import os
import sys
import threading
import time
from datetime import datetime
from tkinter import filedialog, messagebox
from typing import Any

import customtkinter as ctk
import pystray
from PIL import Image

from assets.icon_generator import ensure_assets
from config.settings import (
    APP_NAME,
    APP_VERSION,
    get_theme,
    load_settings,
    recommended_rest_minutes,
    resource_path,
    save_settings,
    setup_logging,
)
from core.achievement_manager import AchievementManager
from core.activity_monitor import ActivityMonitor
from core.reward_engine import BreakRewardOutcome, RewardEngine
from core.simulation import SimulationRunner
from core.sleep_manager import RestEvaluation, SleepManager, get_battery_status
from core.statistics_manager import StatisticsManager
from core.streak_manager import StreakManager
from core.system_integration import SingleInstanceMutex, play_chime, set_windows_startup
from database.db import DatabaseManager
from ui.achievements import AchievementsView
from ui.analytics import AnalyticsView
from ui.components import EarlyWakeDialog, WarningDialog
from ui.dashboard import DashboardView
from ui.fonts import body_font, display_font, load_bundled_fonts
from ui.profile import ProfileView
from ui.settings import SettingsView

logger = setup_logging()


def _greeting_for_hour(hour: int) -> str:
    if hour < 12:
        return "Good morning"
    if hour < 17:
        return "Good afternoon"
    return "Good evening"


class RestModeApp(ctk.CTk):
    """Main CustomTkinter application window and background controller for RestMode V2."""

    def __init__(self, db: DatabaseManager | None = None, headless_tray: bool = False):
        super().__init__()
        self.headless_tray = headless_tray
        self.settings = load_settings()
        self.theme = get_theme(self.settings.get("active_theme"))

        ctk.set_appearance_mode("dark" if self.settings.get("dark_mode", True) else "system")
        load_bundled_fonts()

        icons_dir = resource_path("assets/icons")
        if not (icons_dir / "hero_banner_art.png").exists():
            icons_dir = ensure_assets(icons_dir)
        self.icons_dir = icons_dir

        self.db = db or DatabaseManager()
        self.db.sync_settings_dict(self.settings)

        self.monitor = ActivityMonitor(
            inactivity_threshold=self.settings["inactivity_threshold_seconds"],
            limit_minutes=self.settings["limit_minutes"],
        )
        self.sleep_mgr = SleepManager()
        self.reward_engine = RewardEngine(self.db)
        self.streak_mgr = StreakManager(self.db)
        self.achievement_mgr = AchievementManager(self.db)
        self.stats_mgr = StatisticsManager(self.db)

        self._session_id = self.db.start_usage_session(self.settings["limit_minutes"])
        self._pending_db_active = 0.0
        self._warning_dialog: WarningDialog | None = None
        self._early_wake_dialog: EarlyWakeDialog | None = None
        self._tray_icon: pystray.Icon | None = None
        self._closing = False
        self._last_low_battery_warn = 0.0

        self.title(f"{APP_NAME} V{APP_VERSION}")
        self.geometry("1220x780")
        self.minsize(1020, 680)
        self.configure(fg_color=self.theme["bg"])

        ico_path = self.icons_dir / "restmode.ico"
        if ico_path.exists() and os.name == "nt":
            try:
                self.iconbitmap(str(ico_path))
            except Exception:
                pass

        self.protocol("WM_DELETE_WINDOW", self._on_window_close)

        self._build_layout()
        self.dashboard_view.sync_limit_selector(self.settings["limit_minutes"])
        self._refresh_all_views()

        if not self.headless_tray:
            self._start_tray()

        self.after(1000, self._tick_loop)

    # ---------------- 3-Zone Espresso Launcher Layout ----------------
    def _build_layout(self) -> None:
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(1, weight=1)

        # 1. Left Vertical Icon Rail
        self.left_rail = ctk.CTkFrame(
            self,
            width=66,
            corner_radius=20,
            fg_color=self.theme["bg_secondary"],
            border_color=self.theme["border"],
            border_width=1,
        )
        self.left_rail.grid(row=0, column=0, rowspan=2, sticky="ns", padx=(14, 10), pady=14)
        self.left_rail.grid_propagate(False)
        self.left_rail.pack_propagate(False)

        logo_path = self.icons_dir / "restmode_logo.png"
        if logo_path.exists():
            self._logo_img = ctk.CTkImage(Image.open(logo_path), size=(34, 34))
            ctk.CTkLabel(self.left_rail, image=self._logo_img, text="").pack(pady=(16, 18))
        else:
            ctk.CTkLabel(
                self.left_rail,
                text="RM",
                font=ctk.CTkFont(size=18, weight="bold"),
                text_color=self.theme["secondary"],
            ).pack(pady=(18, 18))

        self.nav_buttons: dict[str, ctk.CTkButton] = {}
        nav_items = [
            ("dashboard", "⌂", "Dashboard"),
            ("analytics", "📊", "Statistics"),
            ("achievements", "🏆", "Achievements"),
            ("profile", "👤", "Profile & Rewards"),
            ("settings", "⚙", "Settings"),
        ]
        for key, icon, _tip in nav_items:
            btn = ctk.CTkButton(
                self.left_rail,
                text=icon,
                width=42,
                height=42,
                corner_radius=12,
                font=ctk.CTkFont(size=17),
                command=lambda k=key: self.show_page(k),
            )
            btn.pack(pady=5)
            self.nav_buttons[key] = btn

        ctk.CTkFrame(self.left_rail, fg_color="transparent").pack(fill="both", expand=True)

        self.btn_rail_plus = ctk.CTkButton(
            self.left_rail,
            text="+",
            width=40,
            height=40,
            corner_radius=20,
            fg_color=self.theme["card_hover"],
            hover_color=self.theme["primary"],
            text_color=self.theme["primary"],
            font=ctk.CTkFont(size=18, weight="bold"),
            command=self.manual_sleep_now,
        )
        self.btn_rail_plus.pack(pady=(0, 16))

        # 2. Top Header Bar (Greeting + Search + Action Circles)
        self.header = ctk.CTkFrame(self, height=60, fg_color="transparent")
        self.header.grid(row=0, column=1, sticky="ew", padx=(4, 4), pady=(14, 6))
        self.header.grid_propagate(False)

        username = (os.environ.get("USERNAME") or "USER").upper()
        greet_box = ctk.CTkFrame(self.header, fg_color="transparent")
        greet_box.pack(side="left", fill="y")

        greet_line = ctk.CTkFrame(greet_box, fg_color="transparent")
        greet_line.pack(anchor="w", pady=(4, 0))
        self.greeting_lbl = ctk.CTkLabel(
            greet_line,
            text=f"{_greeting_for_hour(datetime.now().hour)}, {username}",
            font=display_font(26),
            text_color=self.theme["text"],
        )
        self.greeting_lbl.pack(side="left")

        self.header_status_lbl = ctk.CTkLabel(
            greet_line,
            text="  ● Monitoring",
            font=body_font(11, "bold"),
            text_color=self.theme["primary"],
        )
        self.header_status_lbl.pack(side="left", padx=(8, 0))

        self.datetime_lbl = ctk.CTkLabel(
            greet_box,
            text=datetime.now().strftime("%a, %d %b %Y · %I:%M:%S %p"),
            font=body_font(10),
            text_color=self.theme["muted"],
        )
        self.datetime_lbl.pack(anchor="w")

        # Far-right action circles
        self.btn_hdr_tray = ctk.CTkButton(
            self.header,
            text="🔔",
            width=40,
            height=40,
            corner_radius=20,
            fg_color=self.theme["bg_secondary"],
            hover_color=self.theme["card_hover"],
            border_color=self.theme["border"],
            border_width=1,
            text_color=self.theme["text"],
            font=ctk.CTkFont(size=15),
            command=self.hide_to_tray,
        )
        self.btn_hdr_tray.pack(side="right", padx=(6, 4))

        self.btn_hdr_sleep = ctk.CTkButton(
            self.header,
            text="⏾",
            width=40,
            height=40,
            corner_radius=20,
            fg_color=self.theme["bg_secondary"],
            hover_color=self.theme["primary"],
            border_color=self.theme["border"],
            border_width=1,
            text_color=self.theme["text"],
            font=ctk.CTkFont(size=15),
            command=self.manual_sleep_now,
        )
        self.btn_hdr_sleep.pack(side="right", padx=6)

        # Search Pill
        self.search_entry = ctk.CTkEntry(
            self.header,
            width=260,
            height=38,
            corner_radius=19,
            placeholder_text="🔍  Search badges, settings, or actions...",
            fg_color=self.theme["bg_secondary"],
            border_color=self.theme["border"],
            border_width=1,
            text_color=self.theme["text"],
            font=body_font(11),
        )
        self.search_entry.pack(side="right", padx=(10, 10))
        self.search_entry.bind("<KeyRelease>", self._on_search_key)
        self.search_entry.bind("<Return>", self._on_search_enter)

        self.toast_lbl = ctk.CTkLabel(
            self.header,
            text="",
            font=body_font(11, "bold"),
            text_color=self.theme["primary"],
        )
        self.toast_lbl.pack(side="right", padx=6)

        # 3. Main Content Views
        self.content = ctk.CTkFrame(self, fg_color=self.theme["bg"], corner_radius=0)
        self.content.grid(row=1, column=1, sticky="nsew", padx=(4, 4), pady=(4, 14))
        self.content.grid_rowconfigure(0, weight=1)
        self.content.grid_columnconfigure(0, weight=1)

        self.dashboard_view = DashboardView(
            self.content,
            theme=self.theme,
            icons_dir=self.icons_dir,
            on_start=self.start_monitoring,
            on_pause=self.pause_monitoring,
            on_resume=self.resume_monitoring,
            on_sleep_now=self.manual_sleep_now,
            on_snooze=self.snooze_reminder,
            on_reset_daily=self.reset_daily_stats,
            on_limit_change=self.set_quick_limit,
            on_finish_rest_early=self.finish_rest_early,
            on_navigate=self.show_page,
        )
        self.analytics_view = AnalyticsView(
            self.content,
            theme=self.theme,
            stats_mgr=self.stats_mgr,
            streak_mgr=self.streak_mgr,
        )
        self.achievements_view = AchievementsView(
            self.content,
            theme=self.theme,
            achievement_mgr=self.achievement_mgr,
            icons_dir=self.icons_dir,
        )
        self.profile_view = ProfileView(
            self.content,
            theme=self.theme,
            db=self.db,
            reward_engine=self.reward_engine,
            streak_mgr=self.streak_mgr,
            achievement_mgr=self.achievement_mgr,
            stats_mgr=self.stats_mgr,
            icons_dir=self.icons_dir,
            on_select_theme=self.change_theme,
        )
        self.settings_view = SettingsView(
            self.content,
            theme=self.theme,
            settings=self.settings,
            on_save=self.save_settings_from_ui,
            on_export_csv=self.export_csv_data,
            on_reset_stats=self.reset_all_stats,
            on_run_simulation=self.run_dev_simulation,
        )

        self.views: dict[str, ctk.CTkFrame] = {
            "dashboard": self.dashboard_view,
            "analytics": self.analytics_view,
            "achievements": self.achievements_view,
            "profile": self.profile_view,
            "settings": self.settings_view,
        }

        # 4. Right Vertical Activity / Badges Rail (mirrors avatar & community strip)
        self.right_rail = ctk.CTkFrame(
            self,
            width=66,
            corner_radius=20,
            fg_color=self.theme["bg_secondary"],
            border_color=self.theme["border"],
            border_width=1,
        )
        self.right_rail.grid(row=0, column=2, rowspan=2, sticky="ns", padx=(10, 14), pady=14)
        self.right_rail.grid_propagate(False)
        self.right_rail.pack_propagate(False)

        self.right_lvl_btn = ctk.CTkButton(
            self.right_rail,
            text="LV1",
            width=42,
            height=42,
            corner_radius=21,
            fg_color=self.theme["primary"],
            hover_color=self.theme["primary_hover"],
            text_color="#1D130D",
            font=display_font(15),
            command=lambda: self.show_page("profile"),
        )
        self.right_lvl_btn.pack(pady=(16, 8))

        self.right_badge_dots: list[ctk.CTkButton] = []
        for idx, glyph in enumerate(("☾", "🔥", "🛡", "★", "☀", "⚡")):
            b = ctk.CTkButton(
                self.right_rail,
                text=glyph,
                width=40,
                height=40,
                corner_radius=20,
                fg_color=self.theme["card_hover"],
                hover_color=self.theme["primary"],
                text_color=self.theme["muted"],
                font=ctk.CTkFont(size=14),
                command=lambda: self.show_page("achievements"),
            )
            b.pack(pady=4)
            self.right_badge_dots.append(b)

        self.right_divider = ctk.CTkFrame(self.right_rail, fg_color=self.theme["border"], height=1, width=34)
        self.right_divider.pack(pady=10)

        self.right_preset_btns: list[ctk.CTkButton] = []
        for lbl, cmd in (
            ("3H", lambda: self.set_quick_limit(180)),
            ("4H", lambda: self.set_quick_limit(240)),
            ("SNZ", self.snooze_reminder),
        ):
            b_pre = ctk.CTkButton(
                self.right_rail,
                text=lbl,
                width=40,
                height=36,
                corner_radius=12,
                fg_color=self.theme["card"],
                hover_color=self.theme["primary"],
                border_color=self.theme["border"],
                border_width=1,
                text_color=self.theme["secondary"],
                font=body_font(10, "bold"),
                command=cmd,
            )
            b_pre.pack(pady=4)
            self.right_preset_btns.append(b_pre)

        self._active_page = "dashboard"
        self.show_page("dashboard")

    def _on_search_key(self, _event=None) -> None:
        q = self.search_entry.get().strip().lower()
        self.achievements_view.set_filter(q)

    def _on_search_enter(self, _event=None) -> None:
        q = self.search_entry.get().strip().lower()
        if not q:
            return
        if "sleep" in q:
            self.manual_sleep_now()
        elif "snooze" in q:
            self.snooze_reminder()
        elif "3h" in q or "180" in q:
            self.set_quick_limit(180)
        elif "4h" in q or "240" in q:
            self.set_quick_limit(240)
        elif any(k in q for k in ("stat", "chart", "analyt")):
            self.show_page("analytics")
        elif any(k in q for k in ("badge", "achiev")):
            self.show_page("achievements")
        elif any(k in q for k in ("prof", "xp", "level", "theme")):
            self.show_page("profile")
        elif any(k in q for k in ("set", "config", "limit", "warn")):
            self.show_page("settings")

    def show_page(self, key: str) -> None:
        self._active_page = key
        for k, view in self.views.items():
            if k == key:
                view.grid(row=0, column=0, sticky="nsew")
            else:
                view.grid_forget()

        for k, btn in self.nav_buttons.items():
            if k == key:
                btn.configure(
                    fg_color=self.theme["primary"],
                    text_color="#1D130D",
                    hover_color=self.theme["primary_hover"],
                )
            else:
                btn.configure(
                    fg_color="transparent",
                    text_color=self.theme["muted"],
                    hover_color=self.theme["card_hover"],
                )

        if key == "analytics":
            self.analytics_view.refresh()
        elif key == "achievements":
            self.achievements_view.refresh()
        elif key == "profile":
            self.profile_view.refresh()
        elif key == "settings":
            self.settings_view.load_from_settings(self.settings)

    def _show_toast(self, message: str, color: str | None = None, duration_ms: int = 5000) -> None:
        self.toast_lbl.configure(text=message, text_color=color or self.theme["primary"])
        self.after(duration_ms, lambda: self.toast_lbl.configure(text=""))

    def _notify_desktop(self, title: str, message: str) -> None:
        if not self.settings.get("notifications_enabled", True):
            return
        play_chime("info", enabled=bool(self.settings.get("sound_enabled", True)))
        if self._tray_icon is not None:
            try:
                self._tray_icon.notify(message, title)
            except Exception:
                pass
        self._show_toast(f"{title}: {message}")

    # ---------------- Actions & Monitoring ----------------
    def start_monitoring(self) -> None:
        self.monitor.start()
        self._refresh_dashboard()
        self._show_toast("Monitoring started")

    def pause_monitoring(self) -> None:
        self.monitor.pause()
        self._refresh_dashboard()
        self._show_toast("Monitoring paused", self.theme["warning"])

    def resume_monitoring(self) -> None:
        self.monitor.resume()
        self._refresh_dashboard()
        self._show_toast("Monitoring resumed")

    def snooze_reminder(self) -> None:
        mins = self.settings["snooze_minutes"]
        self.sleep_mgr.snooze(mins)
        self.db.log_sleep_event("snoozed", f"+{mins} min")
        self._notify_desktop("RestMode Snoozed", f"Sleep postponed for {mins} minutes.")
        self._refresh_dashboard()

    def set_quick_limit(self, minutes: int) -> None:
        lim = max(1, min(720, int(minutes)))
        rest = recommended_rest_minutes(lim)
        self.settings["limit_minutes"] = lim
        self.settings["rest_minutes"] = rest
        self.settings = save_settings(self.settings)
        self.db.sync_settings_dict(self.settings)
        self.monitor.configure(self.settings["inactivity_threshold_seconds"], lim)
        if self.monitor.remaining_seconds() > self.settings["warning_minutes"] * 60:
            self.sleep_mgr.warning_shown = False
        self.dashboard_view.sync_limit_selector(lim)
        self.settings_view.load_from_settings(self.settings)
        self._refresh_dashboard()
        self._show_toast(f"Limit {lim}m · Rest {rest}m (1/4th)")

    def reset_daily_stats(self) -> None:
        if not messagebox.askyesno("Reset Daily Statistics", "Reset today's active usage timer and daily count to 0?"):
            return
        self._flush_usage_to_db()
        self.monitor.reset_daily()
        self.sleep_mgr.reset_cycle_flags()
        self.db.reset_daily_statistics(datetime.now().date().isoformat())
        self._refresh_all_views()
        self._show_toast("Daily statistics reset")

    def manual_sleep_now(self) -> None:
        if self.sleep_mgr.is_sleeping:
            return
        if not messagebox.askyesno(
            "Sleep Now?",
            "Your running applications will stay open. Windows will enter Sleep mode. Continue?",
        ):
            return
        self._execute_sleep("manual_sleep", "User requested Windows Sleep")

    def _execute_sleep(self, event_type: str, details: str) -> None:
        self._flush_usage_to_db()
        self.db.update_usage_session(
            self._session_id,
            self.monitor.active_seconds,
            completed=(event_type == "automatic_sleep"),
            ended_at=datetime.now().isoformat(timespec="seconds"),
        )
        try:
            eval_res = self.sleep_mgr.initiate_sleep(event_type, self.settings["rest_minutes"])
        except Exception as exc:
            logger.error("Sleep failed: %s", exc)
            self.db.log_sleep_event("sleep_failed", str(exc))
            if event_type == "automatic_sleep":
                self.settings["auto_sleep_enabled"] = False
                self.settings = save_settings(self.settings)
                self.settings_view.load_from_settings(self.settings)
            messagebox.showwarning("Windows Sleep Failed", str(exc))
            return

        self.db.log_sleep_event(event_type, details)
        if event_type == "automatic_sleep":
            self.monitor.reset_session()
            self.sleep_mgr.reset_cycle_flags()
            self._session_id = self.db.start_usage_session(self.settings["limit_minutes"])

        if eval_res is not None:
            self._handle_rest_evaluation(eval_res)
        self._refresh_all_views()

    def _handle_rest_evaluation(self, ev: RestEvaluation) -> None:
        self.db.log_sleep_event("wake_detected", f"Slept {int(ev.slept_seconds // 60)} min", ev.slept_seconds)
        if ev.qualifying:
            source_key = f"break:{ev.started_at.isoformat()}:{ev.ended_at.isoformat()}"
            outcome = self.reward_engine.process_break_completion(
                started_at=ev.started_at,
                ended_at=ev.ended_at,
                actual_seconds=ev.slept_seconds,
                target_minutes=self.settings["rest_minutes"],
                trigger_type=ev.trigger_type,
                source_key=source_key,
            )
            self.sleep_mgr.clear_rest()
            self._announce_reward_outcome(outcome)
        elif self.settings["rest_minutes"] > 0 and ev.remaining_rest_seconds > 0:
            slept_m = max(0, int(ev.slept_seconds // 60))
            rem_m = max(1, int((ev.remaining_rest_seconds + 59) // 60))
            self._notify_desktop(
                "Early Wake Detected",
                f"Slept {slept_m}m ({rem_m}m remaining for 30m rest XP).",
            )
            if self.winfo_viewable() and (self._early_wake_dialog is None or not self._early_wake_dialog.winfo_exists()):
                self._early_wake_dialog = EarlyWakeDialog(
                    self,
                    theme=self.theme,
                    slept_minutes=slept_m,
                    remaining_minutes=rem_m,
                    on_continue_rest=self._continue_resting_after_wake,
                    on_resume_monitoring=self._resume_monitoring_after_wake,
                )
        self._refresh_all_views()

    def _continue_resting_after_wake(self) -> None:
        self.monitor.pause()
        self._show_toast("Continuing rest timer — monitoring paused", self.theme["secondary"])
        self._refresh_dashboard()

    def _resume_monitoring_after_wake(self) -> None:
        ev = self.sleep_mgr.finish_rest_now()
        if ev is not None:
            source_key = f"break_short:{ev.started_at.isoformat()}:{ev.ended_at.isoformat()}"
            self.reward_engine.process_break_completion(
                started_at=ev.started_at,
                ended_at=ev.ended_at,
                actual_seconds=ev.slept_seconds,
                target_minutes=self.settings["rest_minutes"],
                trigger_type=ev.trigger_type,
                source_key=source_key,
            )
        self.monitor.resume()
        self._refresh_all_views()

    def finish_rest_early(self) -> None:
        self._resume_monitoring_after_wake()
        self._show_toast("Monitoring resumed")

    def _announce_reward_outcome(self, outcome: BreakRewardOutcome) -> None:
        if outcome.xp_earned > 0:
            self._notify_desktop("Break Completed!", f"+{outcome.xp_earned} XP earned for a 30-min rest!")
        if outcome.leveled_up:
            self._notify_desktop("Level Up!", f"Reached Level {outcome.new_level} — {outcome.new_title}!")
        for ach in outcome.unlocked_achievements:
            self._notify_desktop("Achievement Unlocked!", f"{ach.name} (+{ach.xp_reward} XP)")

    # ---------------- Background Tick ----------------
    def _flush_usage_to_db(self) -> None:
        if self._pending_db_active > 0:
            self.db.record_active_delta(self.monitor.current_date.isoformat(), self._pending_db_active)
            self._pending_db_active = 0.0
        self.db.update_usage_session(self._session_id, self.monitor.active_seconds)

    def _tick_loop(self) -> None:
        if self._closing:
            return
        try:
            self._tick_once()
        except Exception as exc:
            logger.exception("Error inside tick loop: %s", exc)
        self.after(1000, self._tick_loop)

    def _tick_once(self) -> None:
        now_dt = datetime.now()
        username = (os.environ.get("USERNAME") or "USER").upper()
        self.greeting_lbl.configure(text=f"{_greeting_for_hour(now_dt.hour)}, {username}")
        self.datetime_lbl.configure(text=now_dt.strftime("%a, %d %b %Y · %I:%M:%S %p"))

        res = self.monitor.tick()
        if res.day_rolled_over:
            self._flush_usage_to_db()
            self.sleep_mgr.reset_cycle_flags()
            self._session_id = self.db.start_usage_session(self.settings["limit_minutes"])

        if res.added_active_seconds > 0:
            self._pending_db_active += res.added_active_seconds
            if self._pending_db_active >= 15.0:
                self._flush_usage_to_db()

        rest_eval = self.sleep_mgr.check_wake_or_rest_completion(res.dt, res.idle_seconds)
        if rest_eval is not None:
            self._handle_rest_evaluation(rest_eval)

        batt = get_battery_status()
        if batt.get("low_battery") and (time.monotonic() - self._last_low_battery_warn) > 900:
            self._last_low_battery_warn = time.monotonic()
            self._notify_desktop("Low Battery", f"Battery at {batt.get('percent')}% — save work or rest soon.")

        remaining = self.monitor.remaining_seconds()
        auto_on = bool(self.settings["auto_sleep_enabled"])
        warn_mins = int(self.settings["warning_minutes"])

        if self.sleep_mgr.should_warn(remaining, warn_mins, auto_on):
            self.sleep_mgr.warning_shown = True
            self._notify_desktop(
                "Break Approaching",
                f"Automatic Windows Sleep in about {warn_mins} minute(s).",
            )
            if self.winfo_viewable() and (self._warning_dialog is None or not self._warning_dialog.winfo_exists()):
                self._warning_dialog = WarningDialog(
                    self,
                    theme=self.theme,
                    warning_minutes=warn_mins,
                    on_snooze=self.snooze_reminder,
                    on_cancel=self._cancel_upcoming_sleep,
                    on_sleep_now=lambda: self._execute_sleep("manual_sleep", "User triggered sleep from warning"),
                )

        if self.sleep_mgr.should_auto_sleep(remaining, auto_on):
            if self._warning_dialog is not None and self._warning_dialog.winfo_exists():
                self._warning_dialog.destroy()
            self._notify_desktop("Usage Limit Reached", "Entering Windows Sleep mode.")
            self._execute_sleep("automatic_sleep", f"Reached {self.settings['limit_minutes']} min active limit")

        self._refresh_dashboard()

    def _cancel_upcoming_sleep(self) -> None:
        self.sleep_mgr.cancel_upcoming_sleep()
        self.db.log_sleep_event("sleep_cancelled", "User cancelled automatic sleep for this cycle")
        self._show_toast("Automatic sleep cancelled for this cycle", self.theme["warning"])

    # ---------------- View Updates & Settings ----------------
    def _refresh_dashboard(self) -> None:
        summary = self.stats_mgr.get_summary()
        daily_secs = max(summary.today_active_seconds + self._pending_db_active, self.monitor.daily_active_seconds)
        remaining = self.monitor.remaining_seconds()
        warn_secs = self.settings["warning_minutes"] * 60

        if self.sleep_mgr.rest_active:
            status_txt, status_col = "● Resting", self.theme["primary"]
        elif self.monitor.paused or not self.monitor.monitoring:
            status_txt, status_col = "● Paused", self.theme["muted"]
        elif self.sleep_mgr.is_snoozed():
            status_txt, status_col = "● Snoozed", self.theme["primary"]
        elif not self.monitor.currently_active:
            status_txt, status_col = "● Idle", self.theme["muted"]
        elif self.settings["auto_sleep_enabled"] and remaining <= warn_secs:
            status_txt, status_col = "● Break Soon", self.theme["warning"]
        else:
            status_txt, status_col = "● Monitoring", self.theme["primary"]

        self.header_status_lbl.configure(text=f"  {status_txt}", text_color=status_col)
        lvl = self.reward_engine.get_level_progress()
        self.right_lvl_btn.configure(text=f"LV{lvl.level}")

        achievements = self.achievement_mgr.get_all_statuses()
        for idx, btn in enumerate(self.right_badge_dots):
            unlocked = idx < len(achievements) and achievements[idx].unlocked
            btn.configure(
                fg_color=self.theme["primary"] if unlocked else self.theme["card_hover"],
                text_color="#1D130D" if unlocked else self.theme["muted"],
            )

        if self._active_page == "dashboard":
            streak = self.streak_mgr.get_streak_info()
            profile = self.db.get_user_profile()
            events = self.db.get_recent_sleep_events(limit=6)
            unlocked_badges = sum(1 for a in achievements if a.unlocked)
            daily_series = self.stats_mgr.get_daily_series(days=14)
            daily_hours = [d["active_hours"] for d in daily_series]
            xp_series = [float(d["xp_earned"]) for d in daily_series[-7:]]
            self.dashboard_view.update_view(
                active_seconds=self.monitor.active_seconds,
                daily_seconds=daily_secs,
                remaining_seconds=remaining,
                progress_ratio=self.monitor.progress_ratio(),
                status_text=status_txt,
                status_color=status_col,
                level_progress=lvl,
                streak_info=streak,
                total_breaks=profile.total_completed_breaks,
                recent_events=events,
                rest_active=self.sleep_mgr.rest_active,
                rest_remaining_seconds=self.sleep_mgr.current_rest_remaining_seconds(),
                snooze_minutes=self.settings["snooze_minutes"],
                limit_minutes=self.settings["limit_minutes"],
                warning_minutes=self.settings["warning_minutes"],
                rest_minutes=self.settings["rest_minutes"],
                idle_seconds=self.monitor.last_idle_seconds,
                inactivity_threshold=self.settings["inactivity_threshold_seconds"],
                auto_sleep_enabled=bool(self.settings["auto_sleep_enabled"]),
                is_paused=self.monitor.paused or not self.monitor.monitoring,
                is_input_active=self.monitor.currently_active,
                unlocked_badges=unlocked_badges,
                daily_series_hours=daily_hours,
                xp_series=xp_series,
            )

    def _refresh_all_views(self) -> None:
        self._refresh_dashboard()
        if self._active_page == "analytics":
            self.analytics_view.refresh()
        elif self._active_page == "achievements":
            self.achievements_view.refresh()
        elif self._active_page == "profile":
            self.profile_view.refresh()

    def save_settings_from_ui(self, new_settings: dict[str, Any]) -> None:
        old_theme = self.settings.get("active_theme")
        self.settings = save_settings(new_settings)
        self.db.sync_settings_dict(self.settings)
        self.monitor.configure(self.settings["inactivity_threshold_seconds"], self.settings["limit_minutes"])
        self.dashboard_view.sync_limit_selector(self.settings["limit_minutes"])
        self.settings_view.load_from_settings(self.settings)

        if self.monitor.remaining_seconds() > self.settings["warning_minutes"] * 60:
            self.sleep_mgr.warning_shown = False

        ctk.set_appearance_mode("dark" if self.settings.get("dark_mode", True) else "system")
        load_bundled_fonts()

        try:
            set_windows_startup(bool(self.settings["start_with_windows"]))
        except Exception as exc:
            messagebox.showwarning("Startup Setting", str(exc))

        if self.settings.get("active_theme") != old_theme:
            self.change_theme(self.settings["active_theme"])
        else:
            self._refresh_all_views()
        self._show_toast("Settings saved")

    def change_theme(self, theme_key: str) -> None:
        self.settings["active_theme"] = theme_key
        self.settings = save_settings(self.settings)
        self.theme = get_theme(theme_key)
        t = self.theme
        self.configure(fg_color=t["bg"])
        self.left_rail.configure(fg_color=t["bg_secondary"], border_color=t["border"])
        self.btn_rail_plus.configure(fg_color=t["card_hover"], hover_color=t["primary"], text_color=t["primary"])
        self.right_rail.configure(fg_color=t["bg_secondary"], border_color=t["border"])
        self.right_lvl_btn.configure(fg_color=t["primary"], hover_color=t["primary_hover"], text_color=t["bg_secondary"])
        self.right_divider.configure(fg_color=t["border"])
        for b in self.right_preset_btns:
            b.configure(fg_color=t["card"], hover_color=t["primary"], border_color=t["border"], text_color=t["secondary"])

        self.greeting_lbl.configure(text_color=t["text"])
        self.datetime_lbl.configure(text_color=t["muted"])
        self.toast_lbl.configure(text_color=t["primary"])
        self.search_entry.configure(fg_color=t["bg_secondary"], border_color=t["border"], text_color=t["text"])
        self.btn_hdr_tray.configure(fg_color=t["bg_secondary"], hover_color=t["card_hover"], border_color=t["border"], text_color=t["text"])
        self.btn_hdr_sleep.configure(fg_color=t["bg_secondary"], hover_color=t["primary"], border_color=t["border"], text_color=t["text"])

        self.content.configure(fg_color=t["bg"])
        self.dashboard_view.apply_theme(t)
        self.analytics_view.apply_theme(t)
        self.achievements_view.apply_theme(t)
        self.profile_view.apply_theme(t)
        self.settings_view.apply_theme(t)
        self.show_page(self._active_page)
        self._refresh_all_views()

    def export_csv_data(self) -> None:
        folder = filedialog.askdirectory(title="Select Export Folder for RestMode CSVs")
        if not folder:
            return
        files = self.stats_mgr.export_to_csv(folder)
        messagebox.showinfo("Export Complete", f"Exported {len(files)} CSV files to:\n{folder}")

    def reset_all_stats(self) -> None:
        if not messagebox.askyesno(
            "Reset All Statistics?",
            "This clears all recorded usage history, XP, levels, streaks, and achievements. Continue?",
        ):
            return
        self.monitor.reset_daily()
        self.sleep_mgr.clear_rest()
        self.db.reset_all_statistics()
        self._session_id = self.db.start_usage_session(self.settings["limit_minutes"])
        self._refresh_all_views()
        self._show_toast("All statistics reset", self.theme["warning"])

    def run_dev_simulation(self) -> None:
        runner = SimulationRunner(use_isolated_db=True)
        report = runner.run_4h_usage_and_30m_break(
            limit_minutes=self.settings["limit_minutes"],
            warning_minutes=self.settings["warning_minutes"],
            rest_minutes=self.settings["rest_minutes"],
        )
        messagebox.showinfo(
            "Simulation Complete (Isolated Test DB)",
            f"Simulated Active Usage: {int(report.simulated_usage_seconds // 60)} min\n"
            f"Warning Triggered: {report.warning_triggered}\n"
            f"Sleep Triggered: {report.sleep_triggered}\n"
            f"Simulated Rest: {int(report.simulated_rest_seconds // 60)} min\n"
            f"Simulated XP Awarded: +{report.reward_outcome.xp_earned} XP\n"
            f"Simulated Level: Lv.{report.final_level} ({report.final_title})\n\n"
            "Production database and XP were NOT modified.",
        )

    # ---------------- System Tray & Lifecycle ----------------
    def _start_tray(self) -> None:
        logo_path = self.icons_dir / "restmode_logo.png"
        tray_img = Image.open(logo_path) if logo_path.exists() else Image.new("RGBA", (64, 64), (196, 131, 87, 255))

        menu = pystray.Menu(
            pystray.MenuItem("Open Dashboard", lambda _i, _m: self.after(0, self.restore_from_tray), default=True),
            pystray.MenuItem("Pause Monitoring", lambda _i, _m: self.after(0, self.pause_monitoring)),
            pystray.MenuItem("Resume Monitoring", lambda _i, _m: self.after(0, self.resume_monitoring)),
            pystray.MenuItem("Sleep Now", lambda _i, _m: self.after(0, self.manual_sleep_now)),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Exit", lambda _i, _m: self.after(0, self.exit_application)),
        )
        self._tray_icon = pystray.Icon(APP_NAME, tray_img, "RestMode V2 — Monitoring", menu)
        threading.Thread(target=self._tray_icon.run, daemon=True).start()

    def hide_to_tray(self) -> None:
        self._flush_usage_to_db()
        self.withdraw()
        self._notify_desktop("RestMode V2", "Monitoring continues in the system tray.")

    def restore_from_tray(self) -> None:
        self.deiconify()
        self.state("normal")
        self.lift()
        self.focus_force()
        self._refresh_all_views()

    def _on_window_close(self) -> None:
        if self.settings.get("minimize_to_tray", True) and not self.headless_tray:
            self.hide_to_tray()
        else:
            self.exit_application()

    def exit_application(self) -> None:
        if self._closing:
            return
        self._closing = True
        try:
            self._flush_usage_to_db()
            self.db.update_usage_session(
                self._session_id,
                self.monitor.active_seconds,
                ended_at=datetime.now().isoformat(timespec="seconds"),
            )
            save_settings(self.settings)
        except Exception as exc:
            logger.error("Error flushing state on exit: %s", exc)
        if self._tray_icon is not None:
            try:
                self._tray_icon.stop()
            except Exception:
                pass
        self.db.close()
        self.destroy()


def main() -> int:
    setup_logging()
    mutex = SingleInstanceMutex()
    if not mutex.acquire():
        logger.warning("Another instance of RestMode V2 is already running.")
        try:
            root = ctk.CTk()
            root.withdraw()
            messagebox.showinfo("RestMode V2", "RestMode V2 is already running in the system tray.")
            root.destroy()
        except Exception:
            pass
        return 0

    def _excepthook(exc_type, exc_val, exc_tb):
        logger.critical("Unhandled exception", exc_info=(exc_type, exc_val, exc_tb))

    sys.excepthook = _excepthook
    atexit.register(mutex.release)

    app = RestModeApp()
    app.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
