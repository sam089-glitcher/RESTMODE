"""Warm Espresso-Copper Gaming Launcher Dashboard for RestMode V2."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

import customtkinter as ctk
from PIL import Image

from core.reward_engine import LevelProgress
from core.streak_manager import StreakInfo
from ui.espresso_widgets import HorizontalCycleBar, ThickSegmentedDonut
from ui.fonts import body_font, display_font


def _fmt_hms(seconds: float) -> str:
    total = max(0, int(seconds))
    h, rem = divmod(total, 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{s:02d}"


def _fmt_hm(seconds: float) -> str:
    mins = max(0, int(round(seconds / 60)))
    h, m = divmod(mins, 60)
    return f"{h}h {m:02d}m" if h else f"{m}m"


class DashboardView(ctk.CTkScrollableFrame):
    """Launcher-style Dashboard matching the Espresso-Copper reference layout."""

    def __init__(
        self,
        master,
        theme: dict[str, str],
        icons_dir: Path,
        on_start: Callable[[], None],
        on_pause: Callable[[], None],
        on_resume: Callable[[], None],
        on_sleep_now: Callable[[], None],
        on_snooze: Callable[[], None],
        on_reset_daily: Callable[[], None],
        on_limit_change: Callable[[int], None],
        on_finish_rest_early: Callable[[], None],
        on_navigate: Callable[[str], None] | None = None,
        **kwargs,
    ):
        super().__init__(master, fg_color=theme["bg"], **kwargs)
        self.theme = theme
        self.icons_dir = icons_dir
        self._on_limit_change = on_limit_change
        self._on_pause = on_pause
        self._on_resume = on_resume
        self._on_navigate = on_navigate or (lambda _k: None)
        self._is_paused = False
        self._last_limit_minutes = 240

        self.grid_columnconfigure(0, weight=15)
        self.grid_columnconfigure(1, weight=9)

        # ---------------- Rest Countdown Banner (shown only during active rest) ----------------
        self.rest_banner = ctk.CTkFrame(
            self,
            fg_color=theme["card"],
            border_color=theme["primary"],
            border_width=1,
            corner_radius=16,
        )
        rb_inner = ctk.CTkFrame(self.rest_banner, fg_color="transparent")
        rb_inner.pack(fill="x", padx=18, pady=10)
        self.rest_banner_lbl = ctk.CTkLabel(
            rb_inner,
            text="Rest Cycle Active — 30:00 remaining for qualifying break XP",
            font=body_font(12, "bold"),
            text_color=theme["primary"],
        )
        self.rest_banner_lbl.pack(side="left")
        self.rest_banner_btn = ctk.CTkButton(
            rb_inner,
            text="Resume Work Early",
            height=28,
            fg_color=theme["card_hover"],
            hover_color=theme["primary"],
            text_color=theme["text"],
            corner_radius=10,
            command=on_finish_rest_early,
        )
        self.rest_banner_btn.pack(side="right")

        # ================= LEFT COLUMN =================
        left_col = ctk.CTkFrame(self, fg_color="transparent")
        left_col.grid(row=1, column=0, sticky="nsew", padx=(0, 14))

        # 1. Hero Banner Card (mirrors SHARDVERSE banner)
        self.hero_card = ctk.CTkFrame(
            left_col,
            fg_color=theme["card"],
            border_color=theme["border"],
            border_width=1,
            corner_radius=20,
        )
        self.hero_card.pack(fill="x", pady=(0, 14))

        hero_inner = ctk.CTkFrame(self.hero_card, fg_color="transparent")
        hero_inner.pack(fill="both", expand=True, padx=20, pady=18)

        hero_txt = ctk.CTkFrame(hero_inner, fg_color="transparent")
        hero_txt.pack(side="left", fill="both", expand=True)

        pills_row = ctk.CTkFrame(hero_txt, fg_color="transparent")
        pills_row.pack(anchor="w", pady=(0, 8))

        self.pill_session = ctk.CTkLabel(
            pills_row,
            text="🔥 Active Session",
            font=body_font(10, "bold"),
            fg_color=theme["primary"],
            text_color="#1D130D",
            corner_radius=12,
            padx=10,
            pady=3,
        )
        self.pill_session.pack(side="left", padx=(0, 6))

        self.pill_auto = ctk.CTkLabel(
            pills_row,
            text="✓ Auto-Sleep",
            font=body_font(10, "bold"),
            fg_color=theme["card_hover"],
            text_color=theme["secondary"],
            corner_radius=12,
            padx=10,
            pady=3,
        )
        self.pill_auto.pack(side="left", padx=(0, 6))

        self.pill_rest = ctk.CTkLabel(
            pills_row,
            text="◷ 30m Rest",
            font=body_font(10, "bold"),
            fg_color=theme["card_hover"],
            text_color=theme["secondary"],
            corner_radius=12,
            padx=10,
            pady=3,
        )
        self.pill_rest.pack(side="left")

        self.hero_timer_lbl = ctk.CTkLabel(
            hero_txt,
            text="00:00:00",
            font=display_font(44),
            text_color=theme["text"],
            anchor="w",
        )
        self.hero_timer_lbl.pack(fill="x")

        self.hero_desc_lbl = ctk.CTkLabel(
            hero_txt,
            text=(
                "RestMode tracks active keyboard & mouse usage in real time and automatically "
                "pauses Windows into Sleep mode while keeping your open apps safe."
            ),
            font=body_font(11),
            text_color=theme["muted"],
            justify="left",
            wraplength=360,
            anchor="w",
        )
        self.hero_desc_lbl.pack(fill="x", pady=(4, 12))

        hero_foot = ctk.CTkFrame(hero_txt, fg_color="transparent")
        hero_foot.pack(anchor="w")

        self.hero_lvl_pill = ctk.CTkButton(
            hero_foot,
            text="Lv.1 · Beginner",
            height=28,
            corner_radius=14,
            fg_color=theme["card_hover"],
            hover_color=theme["primary"],
            text_color=theme["text"],
            font=body_font(11, "bold"),
            command=lambda: self._on_navigate("profile"),
        )
        self.hero_lvl_pill.pack(side="left", padx=(0, 8))

        self.hero_status_pill = ctk.CTkLabel(
            hero_foot,
            text="👍 Monitoring · 0% Limit",
            font=body_font(11, "bold"),
            fg_color="#F5ECE4",
            text_color="#1D130D",
            corner_radius=14,
            padx=12,
            pady=4,
        )
        self.hero_status_pill.pack(side="left")

        # Hero Artwork on right side of banner
        art_path = icons_dir / "hero_banner_art.png"
        if art_path.exists():
            self._hero_art = ctk.CTkImage(Image.open(art_path), size=(210, 165))
            ctk.CTkLabel(hero_inner, image=self._hero_art, text="").pack(side="right", padx=(10, 0))

        # 2. Break Modes & Presets Row (mirrors "New Games" + "See More")
        hdr_modes = ctk.CTkFrame(left_col, fg_color="transparent")
        hdr_modes.pack(fill="x", pady=(0, 8))
        self.lbl_modes_hdr = ctk.CTkLabel(
            hdr_modes,
            text="Break Modes",
            font=display_font(23),
            text_color=theme["text"],
        )
        self.lbl_modes_hdr.pack(side="left")
        self.btn_see_more = ctk.CTkButton(
            hdr_modes,
            text="See More",
            width=70,
            height=24,
            fg_color="transparent",
            hover_color=theme["card"],
            text_color=theme["muted"],
            font=body_font(11),
            command=lambda: self._on_navigate("settings"),
        )
        self.btn_see_more.pack(side="right")

        modes_row = ctk.CTkFrame(left_col, fg_color="transparent")
        modes_row.pack(fill="x", pady=(0, 14))
        modes_row.grid_columnconfigure((0, 1), weight=1)
        modes_row.grid_columnconfigure(2, weight=0)

        # Card 1: 3H Focus Mode
        self.mode_3h_card = self._build_preset_card(
            modes_row,
            title="3H FOCUS MODE",
            desc="180-minute deep work sprint followed by a 45-minute rest (1/4th).",
            active=False,
            on_click=lambda: self._on_limit_change(180),
        )
        self.mode_3h_card.grid(row=0, column=0, sticky="nsew", padx=(0, 10))

        # Card 2: 4H Standard Mode
        self.mode_4h_card = self._build_preset_card(
            modes_row,
            title="4H STANDARD",
            desc="Balanced 240-minute active limit with a 60-minute rest target (1/4th).",
            active=True,
            on_click=lambda: self._on_limit_change(240),
        )
        self.mode_4h_card.grid(row=0, column=1, sticky="nsew", padx=(0, 10))

        # Card 3: Custom Duration Card
        self.mode_custom_card = ctk.CTkFrame(
            modes_row,
            width=150,
            fg_color=theme["card"],
            border_color=theme["border"],
            border_width=1,
            corner_radius=18,
        )
        self.mode_custom_card.grid(row=0, column=2, sticky="nsew")
        self.mode_custom_card.grid_propagate(False)
        self.lbl_custom_hdr = ctk.CTkLabel(
            self.mode_custom_card,
            text="CUSTOM",
            font=display_font(18),
            text_color=theme["text"],
        )
        self.lbl_custom_hdr.pack(pady=(16, 6))
        self.custom_min_entry = ctk.CTkEntry(
            self.mode_custom_card,
            width=86,
            height=30,
            placeholder_text="mins",
            fg_color=theme["card_hover"],
            border_color=theme["border"],
            text_color=theme["text"],
            font=body_font(12, "bold"),
            justify="center",
        )
        self.custom_min_entry.pack(pady=(0, 8))
        self.btn_custom_go = ctk.CTkButton(
            self.mode_custom_card,
            text=">",
            width=40,
            height=40,
            corner_radius=20,
            fg_color=theme["card_hover"],
            hover_color=theme["primary"],
            text_color=theme["text"],
            font=ctk.CTkFont(size=16, weight="bold"),
            command=self._apply_custom_limit,
        )
        self.btn_custom_go.pack(pady=(2, 12))

        # 3. Bottom Current Cycle Bar (mirrors "Last Downloads — FIFA 24")
        hdr_cycle = ctk.CTkFrame(left_col, fg_color="transparent")
        hdr_cycle.pack(fill="x", pady=(0, 8))
        self.lbl_cycle_hdr = ctk.CTkLabel(
            hdr_cycle,
            text="Current Cycle",
            font=display_font(23),
            text_color=theme["text"],
        )
        self.lbl_cycle_hdr.pack(side="left")
        self.btn_reset_cycle_hdr = ctk.CTkButton(
            hdr_cycle,
            text="Reset Daily",
            width=80,
            height=24,
            fg_color="transparent",
            hover_color=theme["card"],
            text_color=theme["muted"],
            font=body_font(11),
            command=on_reset_daily,
        )
        self.btn_reset_cycle_hdr.pack(side="right")

        self.cycle_bar = HorizontalCycleBar(
            left_col,
            theme=theme,
            on_toggle_pause=self._toggle_pause_resume,
            on_reset_daily=on_reset_daily,
        )
        self.cycle_bar.pack(fill="x")

        # ================= RIGHT COLUMN =================
        right_col = ctk.CTkFrame(self, fg_color="transparent")
        right_col.grid(row=1, column=1, sticky="nsew")

        # 1. Quick Action Rows (mirrors Subway Surf > / Mortal Combat > / Call of Duty >)
        self.qa_rows: list[tuple[ctk.CTkFrame, ctk.CTkLabel, ctk.CTkButton, ctk.CTkButton, bool]] = []
        self.qa_btn_start = self._build_action_row(right_col, "▶", "Start / Resume Monitoring", on_start)
        self.qa_btn_snooze = self._build_action_row(right_col, "◷", "Snooze Reminder (15m)", on_snooze)
        self.qa_btn_sleep = self._build_action_row(right_col, "⏾", "Sleep Windows Now", on_sleep_now, highlight=True)

        # 2. Statistics Card with Thick Segmented Donut (mirrors Statistics ->)
        stat_hdr = ctk.CTkFrame(right_col, fg_color="transparent")
        stat_hdr.pack(fill="x", pady=(10, 8))
        self.lbl_stats_hdr = ctk.CTkLabel(
            stat_hdr,
            text="Statistics",
            font=display_font(23),
            text_color=theme["text"],
        )
        self.lbl_stats_hdr.pack(side="left")
        self.btn_stats_arrow = ctk.CTkButton(
            stat_hdr,
            text="→",
            width=34,
            height=26,
            fg_color="transparent",
            hover_color=theme["card"],
            text_color=theme["text"],
            font=ctk.CTkFont(size=16, weight="bold"),
            command=lambda: self._on_navigate("analytics"),
        )
        self.btn_stats_arrow.pack(side="right")

        self.stats_card = ctk.CTkFrame(
            right_col,
            fg_color=theme["card"],
            border_color=theme["border"],
            border_width=1,
            corner_radius=20,
        )
        self.stats_card.pack(fill="both", expand=True)

        self.donut = ThickSegmentedDonut(self.stats_card, bg_color=theme["card"], size=168)
        self.donut.pack(pady=(12, 6))

        badges_row = ctk.CTkFrame(self.stats_card, fg_color="transparent")
        badges_row.pack(fill="x", padx=16, pady=(2, 16))
        badges_row.grid_columnconfigure((0, 1, 2), weight=1)

        self.b_streak_icon, self.b_streak = self._build_circle_stat(badges_row, 0, "🔥", "0 Days", theme["primary"], "#1D130D")
        self.b_breaks_icon, self.b_breaks = self._build_circle_stat(badges_row, 1, "☾", "0 Breaks", theme["text"], "#1D130D")
        self.b_xp_icon, self.b_xp = self._build_circle_stat(badges_row, 2, "★", "0 XP", theme["card_hover"], theme["text"])

    def _build_preset_card(self, parent, title: str, desc: str, active: bool, on_click: Callable[[], None]) -> ctk.CTkFrame:
        card = ctk.CTkFrame(
            parent,
            fg_color=self.theme["card"],
            border_color=self.theme["primary"] if active else self.theme["border"],
            border_width=1,
            corner_radius=18,
            height=154,
        )
        card.grid_propagate(False)
        card.pack_propagate(False)

        top = ctk.CTkFrame(card, fg_color="transparent")
        top.pack(fill="x", padx=12, pady=(12, 8))

        play_btn = ctk.CTkButton(
            top,
            text="▶",
            width=30,
            height=30,
            corner_radius=15,
            fg_color=self.theme["primary"],
            hover_color=self.theme["primary_hover"],
            text_color="#1D130D",
            font=ctk.CTkFont(size=11, weight="bold"),
            command=on_click,
        )
        play_btn.pack(side="left")

        badge_lbl = ctk.CTkLabel(
            top,
            text="✓" if active else "◷",
            width=28,
            height=28,
            corner_radius=14,
            fg_color="#F5ECE4" if active else self.theme["card_hover"],
            text_color="#1D130D" if active else self.theme["text"],
            font=ctk.CTkFont(size=11, weight="bold"),
        )
        badge_lbl.pack(side="right")
        card._play_btn = play_btn  # type: ignore[attr-defined]
        card._status_badge = badge_lbl  # type: ignore[attr-defined]

        title_lbl = ctk.CTkLabel(
            card,
            text=title,
            font=display_font(19),
            text_color=self.theme["text"],
            anchor="w",
        )
        title_lbl.pack(fill="x", padx=14, pady=(4, 2))

        desc_lbl = ctk.CTkLabel(
            card,
            text=desc,
            font=body_font(10),
            text_color=self.theme["muted"],
            justify="left",
            wraplength=175,
            anchor="w",
        )
        desc_lbl.pack(fill="x", padx=14)
        card._title_lbl = title_lbl  # type: ignore[attr-defined]
        card._desc_lbl = desc_lbl  # type: ignore[attr-defined]
        return card

    def _build_action_row(
        self, parent, icon: str, label: str, command: Callable[[], None], highlight: bool = False
    ) -> ctk.CTkButton:
        row = ctk.CTkFrame(
            parent,
            fg_color=self.theme["card"],
            border_color=self.theme["primary"] if highlight else self.theme["border"],
            border_width=1,
            corner_radius=16,
            height=54,
        )
        row.pack(fill="x", pady=(0, 10))
        row.pack_propagate(False)

        ico = ctk.CTkLabel(
            row,
            text=icon,
            width=36,
            height=36,
            corner_radius=10,
            fg_color=self.theme["primary"] if highlight else self.theme["card_hover"],
            text_color="#1D130D" if highlight else self.theme["text"],
            font=ctk.CTkFont(size=14, weight="bold"),
        )
        ico.pack(side="left", padx=(10, 12))

        btn = ctk.CTkButton(
            row,
            text=label,
            anchor="w",
            fg_color="transparent",
            hover_color=self.theme["card_hover"],
            text_color=self.theme["text"],
            font=body_font(12, "bold"),
            command=command,
        )
        btn.pack(side="left", fill="both", expand=True)

        arrow = ctk.CTkButton(
            row,
            text=">",
            width=28,
            fg_color="transparent",
            hover_color=self.theme["card_hover"],
            text_color=self.theme["muted"],
            font=ctk.CTkFont(size=14, weight="bold"),
            command=command,
        )
        arrow.pack(side="right", padx=(0, 8))
        self.qa_rows.append((row, ico, btn, arrow, highlight))
        return btn

    def _build_circle_stat(
        self, parent, col: int, icon: str, text: str, bg_hex: str, fg_hex: str
    ) -> tuple[ctk.CTkLabel, ctk.CTkLabel]:
        box = ctk.CTkFrame(parent, fg_color="transparent")
        box.grid(row=0, column=col)
        ico = ctk.CTkLabel(
            box,
            text=icon,
            width=44,
            height=44,
            corner_radius=22,
            fg_color=bg_hex,
            text_color=fg_hex,
            font=ctk.CTkFont(size=16, weight="bold"),
        )
        ico.pack(pady=(0, 4))
        lbl = ctk.CTkLabel(
            box,
            text=text,
            font=body_font(11, "bold"),
            text_color=self.theme["text"],
        )
        lbl.pack()
        return ico, lbl

    def _toggle_pause_resume(self) -> None:
        if self._is_paused:
            self._on_resume()
        else:
            self._on_pause()

    def _apply_custom_limit(self) -> None:
        try:
            mins = max(1, min(720, int(self.custom_min_entry.get().strip())))
            self._on_limit_change(mins)
        except ValueError:
            pass

    def sync_limit_selector(self, limit_minutes: int) -> None:
        self._last_limit_minutes = limit_minutes
        is_3 = limit_minutes == 180
        is_4 = limit_minutes == 240
        for card, active in ((self.mode_3h_card, is_3), (self.mode_4h_card, is_4)):
            card.configure(
                fg_color=self.theme["card"],
                border_color=self.theme["primary"] if active else self.theme["border"],
            )
            card._play_btn.configure(  # type: ignore[attr-defined]
                fg_color=self.theme["primary"],
                hover_color=self.theme["primary_hover"],
            )
            card._status_badge.configure(  # type: ignore[attr-defined]
                text="✓" if active else "◷",
                fg_color=self.theme["text"] if active else self.theme["card_hover"],
                text_color=self.theme["bg_secondary"] if active else self.theme["text"],
            )
            card._title_lbl.configure(text_color=self.theme["text"])  # type: ignore[attr-defined]
            card._desc_lbl.configure(text_color=self.theme["muted"])  # type: ignore[attr-defined]
        self.mode_custom_card.configure(
            fg_color=self.theme["card"],
            border_color=self.theme["primary"] if (not is_3 and not is_4) else self.theme["border"],
        )
        if not is_3 and not is_4:
            self.custom_min_entry.delete(0, "end")
            self.custom_min_entry.insert(0, str(limit_minutes))

    def update_view(
        self,
        active_seconds: float,
        daily_seconds: float,
        remaining_seconds: float,
        progress_ratio: float,
        status_text: str,
        status_color: str,
        level_progress: LevelProgress,
        streak_info: StreakInfo,
        total_breaks: int,
        recent_events: list[dict[str, Any]],
        rest_active: bool = False,
        rest_remaining_seconds: float = 0.0,
        snooze_minutes: int = 15,
        limit_minutes: int = 240,
        warning_minutes: int = 5,
        rest_minutes: int = 30,
        idle_seconds: float = 0.0,
        inactivity_threshold: int = 60,
        auto_sleep_enabled: bool = True,
        is_paused: bool = False,
        is_input_active: bool = True,
        unlocked_badges: int = 0,
        daily_series_hours: list[float] | None = None,
        xp_series: list[float] | None = None,
    ) -> None:
        self._is_paused = is_paused

        if rest_active:
            self.rest_banner_lbl.configure(
                text=f"Rest Cycle Active — {_fmt_hms(rest_remaining_seconds)} remaining for qualifying 30m break XP"
            )
            self.rest_banner.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 12))
        else:
            self.rest_banner.grid_forget()

        pct = int(round(progress_ratio * 100))
        self.hero_timer_lbl.configure(text=_fmt_hms(active_seconds))
        self.pill_auto.configure(text="✓ Auto-Sleep" if auto_sleep_enabled else "✕ Auto-Sleep Off")
        self.pill_rest.configure(text=f"◷ {rest_minutes}m Rest")
        self.hero_lvl_pill.configure(text=f"Lv.{level_progress.level} · {level_progress.title}")
        self.hero_status_pill.configure(text=f"👍 {status_text.lstrip('● ')} · {pct}%")

        self.qa_btn_snooze.configure(text=f"Snooze Reminder ({snooze_minutes}m)")

        used_m = int(round(active_seconds / 60))
        self.cycle_bar.set_state(
            ratio=progress_ratio,
            remaining_txt="Limit Reached" if remaining_seconds <= 0 else f"{_fmt_hm(remaining_seconds)} left",
            progress_txt=f"{used_m}m of {limit_minutes}m",
            is_paused=is_paused,
            theme=self.theme,
        )

        # Donut: Active vs Remaining vs Daily Total balance
        act_h = max(0.01, active_seconds / 3600.0)
        rem_h = max(0.01, remaining_seconds / 3600.0)
        rest_h = max(0.01, rest_minutes / 60.0)
        self.donut.set_data(
            [
                (act_h, self.theme["primary"]),
                (rem_h, self.theme["secondary"]),
                (rest_h, self.theme["border"]),
            ],
            top_label="Daily Active",
            val_label=_fmt_hm(daily_seconds),
            theme=self.theme,
        )

        self.b_streak.configure(text=f"{streak_info.current_streak}d Streak")
        self.b_breaks.configure(text=f"{total_breaks} Breaks")
        self.b_xp.configure(text=f"{level_progress.total_xp} XP")

    def apply_theme(self, theme: dict[str, str]) -> None:
        self.theme = theme
        self.configure(fg_color=theme["bg"])
        self.rest_banner.configure(fg_color=theme["card"], border_color=theme["primary"])
        self.rest_banner_lbl.configure(text_color=theme["primary"])
        self.rest_banner_btn.configure(fg_color=theme["card_hover"], hover_color=theme["primary"], text_color=theme["text"])

        self.hero_card.configure(fg_color=theme["card"], border_color=theme["border"])
        self.hero_timer_lbl.configure(text_color=theme["text"])
        self.hero_desc_lbl.configure(text_color=theme["muted"])
        self.pill_session.configure(fg_color=theme["primary"], text_color=theme["bg_secondary"])
        self.pill_auto.configure(fg_color=theme["card_hover"], text_color=theme["secondary"])
        self.pill_rest.configure(fg_color=theme["card_hover"], text_color=theme["secondary"])
        self.hero_lvl_pill.configure(fg_color=theme["card_hover"], hover_color=theme["primary"], text_color=theme["text"])
        self.hero_status_pill.configure(fg_color=theme["text"], text_color=theme["bg_secondary"])

        for lbl in (self.lbl_modes_hdr, self.lbl_custom_hdr, self.lbl_cycle_hdr, self.lbl_stats_hdr):
            lbl.configure(text_color=theme["text"])
        for btn in (self.btn_see_more, self.btn_reset_cycle_hdr):
            btn.configure(hover_color=theme["card"], text_color=theme["muted"])
        self.btn_stats_arrow.configure(hover_color=theme["card"], text_color=theme["text"])

        self.custom_min_entry.configure(fg_color=theme["card_hover"], border_color=theme["border"], text_color=theme["text"])
        self.btn_custom_go.configure(fg_color=theme["card_hover"], hover_color=theme["primary"], text_color=theme["text"])
        self.sync_limit_selector(self._last_limit_minutes)

        for row, ico, btn, arrow, highlight in self.qa_rows:
            row.configure(fg_color=theme["card"], border_color=theme["primary"] if highlight else theme["border"])
            ico.configure(
                fg_color=theme["primary"] if highlight else theme["card_hover"],
                text_color=theme["bg_secondary"] if highlight else theme["text"],
            )
            btn.configure(hover_color=theme["card_hover"], text_color=theme["text"])
            arrow.configure(hover_color=theme["card_hover"], text_color=theme["muted"])

        self.stats_card.configure(fg_color=theme["card"], border_color=theme["border"])
        self.b_streak_icon.configure(fg_color=theme["primary"], text_color=theme["bg_secondary"])
        self.b_breaks_icon.configure(fg_color=theme["text"], text_color=theme["bg_secondary"])
        self.b_xp_icon.configure(fg_color=theme["card_hover"], text_color=theme["text"])
        for lbl in (self.b_streak, self.b_breaks, self.b_xp):
            lbl.configure(text_color=theme["text"])
