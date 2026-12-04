"""Reusable CustomTkinter components: progress ring, animated XP bar, cards, and modals."""

from __future__ import annotations

import tkinter as tk
from typing import Callable

import customtkinter as ctk

from ui.fonts import FONT_BODY, FONT_DISPLAY, body_font, display_font


class CircularProgressRing(ctk.CTkFrame):
    """Canvas-drawn circular usage progress ring with smooth animation."""

    def __init__(self, master, theme: dict[str, str], size: int = 190, thickness: int = 14, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        self.theme = theme
        self.size = size
        self.thickness = thickness
        self._current_ratio = 0.0
        self._target_ratio = 0.0
        self._center_primary = "0%"
        self._center_secondary = "Active"
        self._ring_color = theme["primary"]

        self.canvas = tk.Canvas(
            self,
            width=size,
            height=size,
            bg=theme["card"],
            highlightthickness=0,
            bd=0,
        )
        self.canvas.pack()
        self._draw_ring()

    def apply_theme(self, theme: dict[str, str]) -> None:
        self.theme = theme
        self.canvas.configure(bg=theme["card"])
        self._draw_ring()

    def set_progress(self, ratio: float, primary_text: str, secondary_text: str, ring_color: str | None = None) -> None:
        self._target_ratio = max(0.0, min(1.0, float(ratio)))
        self._center_primary = primary_text
        self._center_secondary = secondary_text
        if ring_color:
            self._ring_color = ring_color
        if abs(self._current_ratio - self._target_ratio) < 0.005:
            self._current_ratio = self._target_ratio
            self._draw_ring()
        else:
            self._animate_step()

    def _animate_step(self) -> None:
        diff = self._target_ratio - self._current_ratio
        if abs(diff) <= 0.015:
            self._current_ratio = self._target_ratio
            self._draw_ring()
            return
        self._current_ratio += diff * 0.35
        self._draw_ring()
        self.after(20, self._animate_step)

    def _draw_ring(self) -> None:
        self.canvas.delete("all")
        pad = self.thickness + 6
        x0, y0, x1, y1 = pad, pad, self.size - pad, self.size - pad

        # Track circle
        self.canvas.create_oval(
            x0,
            y0,
            x1,
            y1,
            outline=self.theme["border"],
            width=self.thickness,
        )

        # Active arc (90 deg is 12 o'clock, negative extent draws clockwise)
        extent = -360.0 * self._current_ratio
        if abs(extent) > 0.5:
            self.canvas.create_arc(
                x0,
                y0,
                x1,
                y1,
                start=90,
                extent=extent,
                style=tk.ARC,
                outline=self._ring_color,
                width=self.thickness,
            )

        cx = self.size / 2
        cy = self.size / 2
        self.canvas.create_text(
            cx,
            cy - 10,
            text=self._center_primary,
            fill=self.theme["text"],
            font=(FONT_DISPLAY, 26),
        )
        self.canvas.create_text(
            cx,
            cy + 18,
            text=self._center_secondary,
            fill=self.theme["muted"],
            font=(FONT_BODY, 10),
        )


class AnimatedXPBar(ctk.CTkFrame):
    """Smoothly animated XP progress bar with gold/secondary accent."""

    def __init__(self, master, theme: dict[str, str], height: int = 12, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        self.theme = theme
        self._bar = ctk.CTkProgressBar(
            self,
            height=height,
            corner_radius=height // 2,
            fg_color=theme["bg_secondary"],
            progress_color=theme["primary"],
        )
        self._bar.pack(fill="x", expand=True)
        self._bar.set(0.0)
        self._current = 0.0
        self._target = 0.0

    def apply_theme(self, theme: dict[str, str]) -> None:
        self.theme = theme
        self._bar.configure(fg_color=theme["bg_secondary"], progress_color=theme["primary"])

    def set_ratio(self, ratio: float) -> None:
        self._target = max(0.0, min(1.0, float(ratio)))
        self._animate()

    def _animate(self) -> None:
        diff = self._target - self._current
        if abs(diff) <= 0.01:
            self._current = self._target
            self._bar.set(self._current)
            return
        self._current += diff * 0.3
        self._bar.set(self._current)
        self.after(20, self._animate)


class StatCard(ctk.CTkFrame):
    """Consistent rounded KPI card."""

    def __init__(
        self,
        master,
        theme: dict[str, str],
        title: str,
        value: str = "0",
        subtitle: str = "",
        accent_color: str | None = None,
        **kwargs,
    ):
        super().__init__(
            master,
            fg_color=theme["card"],
            border_color=theme["border"],
            border_width=1,
            corner_radius=14,
            **kwargs,
        )
        self.theme = theme
        self._accent = accent_color or theme["text"]

        self.title_lbl = ctk.CTkLabel(
            self,
            text=title,
            font=body_font(11, "bold"),
            text_color=theme["muted"],
            anchor="w",
        )
        self.title_lbl.pack(fill="x", padx=16, pady=(14, 2))

        self.val_lbl = ctk.CTkLabel(
            self,
            text=value,
            font=display_font(26),
            text_color=self._accent,
            anchor="w",
        )
        self.val_lbl.pack(fill="x", padx=16, pady=(0, 2))

        self.sub_lbl = ctk.CTkLabel(
            self,
            text=subtitle,
            font=body_font(11),
            text_color=theme["muted"],
            anchor="w",
        )
        self.sub_lbl.pack(fill="x", padx=16, pady=(0, 14))

    def update_values(self, value: str, subtitle: str | None = None) -> None:
        self.val_lbl.configure(text=value)
        if subtitle is not None:
            self.sub_lbl.configure(text=subtitle)

    def apply_theme(self, theme: dict[str, str], accent_color: str | None = None) -> None:
        self.theme = theme
        self.configure(fg_color=theme["card"], border_color=theme["border"])
        self.title_lbl.configure(text_color=theme["muted"])
        self.val_lbl.configure(text_color=accent_color or self._accent)
        self.sub_lbl.configure(text_color=theme["muted"])


class WarningDialog(ctk.CTkToplevel):
    """Non-blocking 5-minute sleep warning modal with Snooze, Cancel, and Sleep Now actions."""

    def __init__(
        self,
        master,
        theme: dict[str, str],
        warning_minutes: int,
        on_snooze: Callable[[], None],
        on_cancel: Callable[[], None],
        on_sleep_now: Callable[[], None],
    ):
        super().__init__(master)
        self.title("RestMode — Rest Approaching")
        self.geometry("430x230")
        self.resizable(False, False)
        self.configure(fg_color=theme["bg_secondary"])
        self.attributes("-topmost", True)

        card = ctk.CTkFrame(
            self,
            fg_color=theme["card"],
            border_color=theme["warning"],
            border_width=1,
            corner_radius=16,
        )
        card.pack(fill="both", expand=True, padx=16, pady=16)

        ctk.CTkLabel(
            card,
            text="Planned Rest Approaching",
            font=display_font(22),
            text_color=theme["warning"],
        ).pack(anchor="w", padx=20, pady=(18, 6))

        ctk.CTkLabel(
            card,
            text=(
                f"Automatic Windows Sleep will begin in about {warning_minutes} minute(s).\n"
                "All open applications will stay open during Sleep."
            ),
            font=body_font(12),
            text_color=theme["text"],
            justify="left",
            wraplength=360,
        ).pack(anchor="w", padx=20, pady=(0, 18))

        btn_row = ctk.CTkFrame(card, fg_color="transparent")
        btn_row.pack(fill="x", padx=20, pady=(0, 16))

        def _wrap(cb):
            def _inner():
                self.destroy()
                cb()

            return _inner

        ctk.CTkButton(
            btn_row,
            text="Snooze",
            fg_color=theme["bg_secondary"],
            hover_color=theme["card_hover"],
            border_color=theme["border"],
            border_width=1,
            width=95,
            command=_wrap(on_snooze),
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            btn_row,
            text="Cancel Sleep",
            fg_color=theme["bg_secondary"],
            hover_color=theme["card_hover"],
            border_color=theme["border"],
            border_width=1,
            width=110,
            command=_wrap(on_cancel),
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            btn_row,
            text="Sleep Now",
            fg_color=theme["primary"],
            hover_color=theme["primary_hover"],
            width=110,
            command=_wrap(on_sleep_now),
        ).pack(side="right")


class EarlyWakeDialog(ctk.CTkToplevel):
    """Non-blocking early-wake reminder offering Continue Resting or Resume Monitoring."""

    def __init__(
        self,
        master,
        theme: dict[str, str],
        slept_minutes: int,
        remaining_minutes: int,
        on_continue_rest: Callable[[], None],
        on_resume_monitoring: Callable[[], None],
    ):
        super().__init__(master)
        self.title("RestMode — Early Wake Detected")
        self.geometry("450x245")
        self.resizable(False, False)
        self.configure(fg_color=theme["bg_secondary"])
        self.attributes("-topmost", True)

        card = ctk.CTkFrame(
            self,
            fg_color=theme["card"],
            border_color=theme["secondary"],
            border_width=1,
            corner_radius=16,
        )
        card.pack(fill="both", expand=True, padx=16, pady=16)

        ctk.CTkLabel(
            card,
            text="Woke Before 30-Min Rest Target",
            font=display_font(21),
            text_color=theme["secondary"],
        ).pack(anchor="w", padx=20, pady=(18, 6))

        ctk.CTkLabel(
            card,
            text=(
                f"Recorded sleep: {slept_minutes} min. About {remaining_minutes} min remain to reach "
                "your 30-minute qualifying rest target for full XP.\n"
                "You are never locked out — choose how you want to proceed:"
            ),
            font=body_font(12),
            text_color=theme["text"],
            justify="left",
            wraplength=380,
        ).pack(anchor="w", padx=20, pady=(0, 18))

        btn_row = ctk.CTkFrame(card, fg_color="transparent")
        btn_row.pack(fill="x", padx=20, pady=(0, 16))

        def _wrap(cb):
            def _inner():
                self.destroy()
                cb()

            return _inner

        ctk.CTkButton(
            btn_row,
            text="Resume Monitoring",
            fg_color=theme["bg_secondary"],
            hover_color=theme["card_hover"],
            border_color=theme["border"],
            border_width=1,
            width=155,
            command=_wrap(on_resume_monitoring),
        ).pack(side="left", padx=(0, 10))

        ctk.CTkButton(
            btn_row,
            text="Continue Resting",
            fg_color=theme["secondary"],
            text_color="#0D1117",
            hover_color=theme["primary_hover"],
            width=165,
            command=_wrap(on_continue_rest),
        ).pack(side="right")
