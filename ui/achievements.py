"""Achievements screen in Espresso-Copper Gaming Launcher style."""

from __future__ import annotations

from pathlib import Path

import customtkinter as ctk
from PIL import Image

from core.achievement_manager import AchievementManager
from ui.fonts import body_font, display_font


class AchievementsView(ctk.CTkScrollableFrame):
    """Displays all 8 collectible RestMode V2 achievement badges in espresso-copper cards."""

    def __init__(
        self,
        master,
        theme: dict[str, str],
        achievement_mgr: AchievementManager,
        icons_dir: Path,
        **kwargs,
    ):
        super().__init__(master, fg_color=theme["bg"], **kwargs)
        self.theme = theme
        self.achievement_mgr = achievement_mgr
        self.icons_dir = icons_dir
        self._img_cache: dict[str, ctk.CTkImage] = {}
        self._filter_query = ""

        # Top Hero Summary Banner
        self.banner_card = ctk.CTkFrame(
            self,
            fg_color=theme["card"],
            border_color=theme["border"],
            border_width=1,
            corner_radius=20,
        )
        self.banner_card.pack(fill="x", pady=(0, 14))

        b_in = ctk.CTkFrame(self.banner_card, fg_color="transparent")
        b_in.pack(fill="x", padx=22, pady=18)

        b_top = ctk.CTkFrame(b_in, fg_color="transparent")
        b_top.pack(fill="x", pady=(0, 8))
        self.hdr_title = ctk.CTkLabel(
            b_top,
            text="Achievements & Milestones",
            font=display_font(28),
            text_color=theme["text"],
        )
        self.hdr_title.pack(side="left")

        self.summary_pill = ctk.CTkLabel(
            b_top,
            text="0 / 8 Unlocked",
            font=body_font(11, "bold"),
            fg_color=theme["primary"],
            text_color="#1D130D",
            corner_radius=12,
            padx=12,
            pady=4,
        )
        self.summary_pill.pack(side="right")

        self.banner_bar = ctk.CTkProgressBar(
            b_in,
            height=10,
            corner_radius=5,
            fg_color=theme["card_hover"],
            progress_color=theme["primary"],
        )
        self.banner_bar.pack(fill="x")
        self.banner_bar.set(0.0)

        self.grid_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.grid_frame.pack(fill="both", expand=True)
        self.grid_frame.grid_columnconfigure((0, 1), weight=1)

    def set_filter(self, query: str) -> None:
        self._filter_query = query.strip().lower()
        self.refresh()

    def _get_badge_image(self, icon_name: str, unlocked: bool) -> ctk.CTkImage | None:
        key = f"{icon_name}_{'u' if unlocked else 'l'}"
        if key in self._img_cache:
            return self._img_cache[key]
        fname = f"{icon_name}.png" if unlocked else f"{icon_name}_locked.png"
        fpath = self.icons_dir / fname
        if not fpath.exists():
            return None
        pil_img = Image.open(fpath)
        c_img = ctk.CTkImage(light_image=pil_img, dark_image=pil_img, size=(56, 56))
        self._img_cache[key] = c_img
        return c_img

    def refresh(self) -> None:
        for child in self.grid_frame.winfo_children():
            child.destroy()

        statuses = self.achievement_mgr.get_all_statuses()
        unlocked_count = sum(1 for s in statuses if s.unlocked)
        self.summary_pill.configure(text=f"{unlocked_count} / {len(statuses)} Unlocked")
        self.banner_bar.set(unlocked_count / max(1, len(statuses)))

        visible = [
            s
            for s in statuses
            if not self._filter_query
            or self._filter_query in f"{s.name} {s.description} {s.condition_text}".lower()
        ]

        for idx, st in enumerate(visible):
            r, c = divmod(idx, 2)
            card = ctk.CTkFrame(
                self.grid_frame,
                fg_color=self.theme["card"],
                border_color=self.theme["primary"] if st.unlocked else self.theme["border"],
                border_width=1,
                corner_radius=18,
            )
            card.grid(row=r, column=c, sticky="nsew", padx=(0 if c == 0 else 7, 7 if c == 0 else 0), pady=(0, 12))

            row = ctk.CTkFrame(card, fg_color="transparent")
            row.pack(fill="both", expand=True, padx=16, pady=14)

            img = self._get_badge_image(st.icon_name, st.unlocked)
            if img is not None:
                ctk.CTkLabel(row, image=img, text="").pack(side="left", padx=(0, 14))

            info = ctk.CTkFrame(row, fg_color="transparent")
            info.pack(side="left", fill="both", expand=True)

            top_line = ctk.CTkFrame(info, fg_color="transparent")
            top_line.pack(fill="x")
            ctk.CTkLabel(
                top_line,
                text=st.name,
                font=display_font(20),
                text_color=self.theme["text"] if st.unlocked else self.theme["secondary"],
            ).pack(side="left")

            ctk.CTkLabel(
                top_line,
                text=f"+{st.xp_reward} XP · {'UNLOCKED' if st.unlocked else 'LOCKED'}",
                font=body_font(10, "bold"),
                fg_color=self.theme["primary"] if st.unlocked else self.theme["card_hover"],
                text_color="#1D130D" if st.unlocked else self.theme["muted"],
                corner_radius=8,
                padx=8,
                pady=2,
            ).pack(side="right")

            ctk.CTkLabel(
                info,
                text=st.description,
                font=body_font(11),
                text_color=self.theme["muted"],
                anchor="w",
                wraplength=280,
                justify="left",
            ).pack(fill="x", pady=(4, 8))

            prog = ctk.CTkProgressBar(
                info,
                height=7,
                corner_radius=4,
                fg_color=self.theme["card_hover"],
                progress_color=self.theme["primary"] if st.unlocked else self.theme["muted"],
            )
            prog.pack(fill="x", pady=(0, 4))
            prog.set(min(1.0, st.progress_current / max(1, st.progress_target)))

            footer_txt = (
                f"✓ Unlocked {st.unlocked_at.replace('T', ' ')}"
                if st.unlocked and st.unlocked_at
                else f"Progress: {st.progress_current} / {st.progress_target} ({st.condition_text})"
            )
            ctk.CTkLabel(
                info,
                text=footer_txt,
                font=body_font(10),
                text_color=self.theme["primary"] if st.unlocked else self.theme["muted"],
                anchor="w",
            ).pack(fill="x")

    def apply_theme(self, theme: dict[str, str]) -> None:
        self.theme = theme
        self.configure(fg_color=theme["bg"])
        self.hdr_title.configure(text_color=theme["text"])
        self.banner_card.configure(fg_color=theme["card"], border_color=theme["border"])
        self.summary_pill.configure(fg_color=theme["primary"], text_color=theme["bg_secondary"])
        self.banner_bar.configure(fg_color=theme["card_hover"], progress_color=theme["primary"])
        self.refresh()
