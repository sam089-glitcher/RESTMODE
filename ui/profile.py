"""Rewards & Profile screen in Espresso-Copper Launcher aesthetic."""

from __future__ import annotations

from pathlib import Path
from typing import Callable

import customtkinter as ctk
from PIL import Image

from config.settings import THEMES
from core.achievement_manager import AchievementManager
from core.reward_engine import RewardEngine
from core.statistics_manager import StatisticsManager
from core.streak_manager import StreakManager
from database.db import DatabaseManager
from database.models import LEVEL_THRESHOLDS
from ui.components import AnimatedXPBar
from ui.fonts import body_font, display_font


class ProfileView(ctk.CTkScrollableFrame):
    """Profile page showing level, XP, streaks, unlockable themes, and rank ladder."""

    def __init__(
        self,
        master,
        theme: dict[str, str],
        db: DatabaseManager,
        reward_engine: RewardEngine,
        streak_mgr: StreakManager,
        achievement_mgr: AchievementManager,
        stats_mgr: StatisticsManager,
        icons_dir: Path,
        on_select_theme: Callable[[str], None],
        **kwargs,
    ):
        super().__init__(master, fg_color=theme["bg"], **kwargs)
        self.theme = theme
        self._kpi_tiles: list[tuple[ctk.CTkFrame, ctk.CTkLabel, ctk.CTkLabel, ctk.CTkLabel, str]] = []
        self.db = db
        self.reward_engine = reward_engine
        self.streak_mgr = streak_mgr
        self.achievement_mgr = achievement_mgr
        self.stats_mgr = stats_mgr
        self.icons_dir = icons_dir
        self._on_select_theme = on_select_theme

        logo_path = icons_dir / "restmode_logo.png"
        self._avatar_img = ctk.CTkImage(Image.open(logo_path), size=(72, 72)) if logo_path.exists() else None

        # Top Hero Profile Banner
        self.hero_card = ctk.CTkFrame(
            self,
            fg_color=theme["card"],
            border_color=theme["border"],
            border_width=1,
            corner_radius=20,
        )
        self.hero_card.pack(fill="x", pady=(0, 14))

        hero_top = ctk.CTkFrame(self.hero_card, fg_color="transparent")
        hero_top.pack(fill="x", padx=22, pady=(20, 14))

        if self._avatar_img is not None:
            ctk.CTkLabel(hero_top, image=self._avatar_img, text="").pack(side="left", padx=(0, 18))

        info = ctk.CTkFrame(hero_top, fg_color="transparent")
        info.pack(side="left", fill="both", expand=True)

        self.name_lbl = ctk.CTkLabel(
            info,
            text="RestModeUser",
            font=display_font(30),
            text_color=theme["text"],
            anchor="w",
        )
        self.name_lbl.pack(fill="x")

        self.title_lbl = ctk.CTkLabel(
            info,
            text="Level 1 · Beginner",
            font=body_font(13, "bold"),
            text_color=theme["primary"],
            anchor="w",
        )
        self.title_lbl.pack(fill="x", pady=(2, 8))

        self.xp_bar = AnimatedXPBar(info, theme=theme, height=10)
        self.xp_bar.pack(fill="x")

        self.xp_sub_lbl = ctk.CTkLabel(
            info,
            text="0 XP total",
            font=body_font(11),
            text_color=theme["muted"],
            anchor="w",
        )
        self.xp_sub_lbl.pack(fill="x", pady=(6, 0))

        # 4 Circular-Accent KPI Tiles
        kpi = ctk.CTkFrame(self, fg_color="transparent")
        kpi.pack(fill="x", pady=(0, 14))
        kpi.grid_columnconfigure((0, 1, 2, 3), weight=1)

        self.k_xp = self._kpi_tile(kpi, 0, "★", "TOTAL XP", "0 XP", "primary")
        self.k_streak = self._kpi_tile(kpi, 1, "🔥", "CURRENT STREAK", "0 Days", "text")
        self.k_breaks = self._kpi_tile(kpi, 2, "☾", "COMPLETED BREAKS", "0", "secondary")
        self.k_badges = self._kpi_tile(kpi, 3, "✓", "BADGES", "0 / 8", "card_hover")

        # Bottom 2-Column Split: Rank Progression & Unlockable Themes
        cols = ctk.CTkFrame(self, fg_color="transparent")
        cols.pack(fill="both", expand=True)
        cols.grid_columnconfigure(0, weight=1)
        cols.grid_columnconfigure(1, weight=1)

        self.levels_card = ctk.CTkFrame(
            cols,
            fg_color=theme["card"],
            border_color=theme["border"],
            border_width=1,
            corner_radius=20,
        )
        self.levels_card.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        self.lbl_levels_hdr = ctk.CTkLabel(
            self.levels_card,
            text="Level & Title Progression",
            font=display_font(21),
            text_color=theme["text"],
            anchor="w",
        )
        self.lbl_levels_hdr.pack(fill="x", padx=18, pady=(16, 10))
        self.levels_list = ctk.CTkFrame(self.levels_card, fg_color="transparent")
        self.levels_list.pack(fill="both", expand=True, padx=16, pady=(0, 16))

        self.themes_card = ctk.CTkFrame(
            cols,
            fg_color=theme["card"],
            border_color=theme["border"],
            border_width=1,
            corner_radius=20,
        )
        self.themes_card.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        self.lbl_themes_hdr = ctk.CTkLabel(
            self.themes_card,
            text="Unlockable Themes (Free)",
            font=display_font(21),
            text_color=theme["text"],
            anchor="w",
        )
        self.lbl_themes_hdr.pack(fill="x", padx=18, pady=(16, 10))
        self.themes_list = ctk.CTkFrame(self.themes_card, fg_color="transparent")
        self.themes_list.pack(fill="both", expand=True, padx=16, pady=(0, 16))

    def _kpi_tile(self, parent, col: int, icon: str, title: str, val: str, color_role: str) -> ctk.CTkLabel:
        card = ctk.CTkFrame(
            parent,
            fg_color=self.theme["card"],
            border_color=self.theme["border"],
            border_width=1,
            corner_radius=18,
        )
        card.grid(row=0, column=col, sticky="nsew", padx=(0 if col == 0 else 6, 6 if col < 3 else 0))

        top = ctk.CTkFrame(card, fg_color="transparent")
        top.pack(fill="x", padx=14, pady=(14, 6))
        bg = self.theme[color_role]
        fg = self.theme["text"] if color_role == "card_hover" else self.theme["bg_secondary"]
        ico = ctk.CTkLabel(
            top,
            text=icon,
            width=36,
            height=36,
            corner_radius=18,
            fg_color=bg,
            text_color=fg,
            font=ctk.CTkFont(size=14, weight="bold"),
        )
        ico.pack(side="left")
        t_lbl = ctk.CTkLabel(
            top,
            text=title,
            font=body_font(10, "bold"),
            text_color=self.theme["muted"],
        )
        t_lbl.pack(side="right")

        lbl = ctk.CTkLabel(
            card,
            text=val,
            font=display_font(26),
            text_color=self.theme["text"],
            anchor="w",
        )
        lbl.pack(fill="x", padx=16, pady=(0, 14))
        self._kpi_tiles.append((card, ico, t_lbl, lbl, color_role))
        return lbl

    def refresh(self) -> None:
        profile = self.db.get_user_profile()
        lvl = self.reward_engine.get_level_progress()
        streak = self.streak_mgr.get_streak_info()
        achievements = self.achievement_mgr.get_all_statuses()
        unlocked_cnt = sum(1 for a in achievements if a.unlocked)

        self.name_lbl.configure(text=profile.username)
        self.title_lbl.configure(text=f"Level {lvl.level} · {lvl.title}")
        self.xp_bar.set_ratio(lvl.progress_ratio)
        if lvl.next_level_xp is not None:
            self.xp_sub_lbl.configure(
                text=f"{lvl.total_xp} XP total · {lvl.xp_needed_for_next} XP to Level {lvl.level + 1}"
            )
        else:
            self.xp_sub_lbl.configure(text=f"{lvl.total_xp} XP total · Maximum Level Reached!")

        self.k_xp.configure(text=f"{lvl.total_xp} XP")
        self.k_streak.configure(text=f"{streak.current_streak} Days")
        self.k_breaks.configure(text=str(profile.total_completed_breaks))
        self.k_badges.configure(text=f"{unlocked_cnt} / {len(achievements)}")

        # Themes rows (launcher chevron style)
        for w in self.themes_list.winfo_children():
            w.destroy()
        for t_key, t_data in THEMES.items():
            req_lvl = int(t_data["unlock_level"])
            unlocked = lvl.level >= req_lvl
            active = t_data["name"] == self.theme["name"]

            row = ctk.CTkFrame(self.themes_list, fg_color=self.theme["card_hover"], corner_radius=12)
            row.pack(fill="x", pady=4)
            ctk.CTkLabel(
                row,
                text="●",
                width=24,
                text_color=t_data["primary"],
                font=ctk.CTkFont(size=14),
            ).pack(side="left", padx=(10, 4))
            ctk.CTkLabel(
                row,
                text=f"{t_data['name']} (Lv.{req_lvl})",
                font=body_font(12, "bold"),
                text_color=self.theme["text"] if unlocked else self.theme["muted"],
            ).pack(side="left", padx=4, pady=10)

            btn_txt = "Equipped ✓" if active else ("Equip >" if unlocked else f"Lv.{req_lvl}")
            ctk.CTkButton(
                row,
                text=btn_txt,
                width=96,
                height=28,
                corner_radius=10,
                state="normal" if unlocked and not active else "disabled",
                fg_color=self.theme["primary"] if (unlocked or active) else self.theme["card"],
                text_color="#1D130D" if (unlocked or active) else self.theme["muted"],
                font=body_font(11, "bold"),
                command=lambda k=t_key: self._on_select_theme(k),
            ).pack(side="right", padx=10)

        # Level ladder
        for w in self.levels_list.winfo_children():
            w.destroy()
        for lv_num, lv_title, req_xp in LEVEL_THRESHOLDS:
            reached = lvl.level >= lv_num
            row = ctk.CTkFrame(self.levels_list, fg_color=self.theme["card_hover"], corner_radius=12)
            row.pack(fill="x", pady=3)
            ctk.CTkLabel(
                row,
                text=f"Lv.{lv_num} · {lv_title}",
                font=body_font(12, "bold"),
                text_color=self.theme["primary"] if reached else self.theme["muted"],
            ).pack(side="left", padx=12, pady=8)
            ctk.CTkLabel(
                row,
                text=f"{req_xp} XP" + ("  ✓" if reached else ""),
                font=body_font(11, "bold"),
                text_color=self.theme["secondary"] if reached else self.theme["muted"],
            ).pack(side="right", padx=12)

    def apply_theme(self, theme: dict[str, str]) -> None:
        self.theme = theme
        self.configure(fg_color=theme["bg"])
        self.name_lbl.configure(text_color=theme["text"])
        self.title_lbl.configure(text_color=theme["primary"])
        self.xp_sub_lbl.configure(text_color=theme["muted"])
        self.lbl_levels_hdr.configure(text_color=theme["text"])
        self.lbl_themes_hdr.configure(text_color=theme["text"])
        for c in (self.hero_card, self.themes_card, self.levels_card):
            c.configure(fg_color=theme["card"], border_color=theme["border"])
        for card, ico, t_lbl, val_lbl, role in self._kpi_tiles:
            card.configure(fg_color=theme["card"], border_color=theme["border"])
            fg = theme["text"] if role == "card_hover" else theme["bg_secondary"]
            ico.configure(fg_color=theme[role], text_color=fg)
            t_lbl.configure(text_color=theme["muted"])
            val_lbl.configure(text_color=theme["text"])
        self.xp_bar.apply_theme(theme)
        self.refresh()
