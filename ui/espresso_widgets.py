"""Custom canvas widgets for the Espresso Copper gaming-launcher aesthetic."""

from __future__ import annotations

import tkinter as tk
from typing import Callable

import customtkinter as ctk

from ui.fonts import FONT_BODY, FONT_DISPLAY, body_font, display_font


class ThickSegmentedDonut(tk.Canvas):
    """Thick 3-segment circular donut chart matching the bottom-right Statistics card."""

    def __init__(self, master, bg_color: str = "#19100B", size: int = 164, **kwargs):
        super().__init__(master, width=size, height=size, bg=bg_color, highlightthickness=0, bd=0, **kwargs)
        self.size = size
        self._bg = bg_color
        self._segments: list[tuple[float, str]] = [
            (0.35, "#C48357"),
            (0.35, "#DFC7B4"),
            (0.30, "#7D5236"),
        ]
        self._top_label = "Total Active"
        self._val_label = "0h 00m"
        self._muted = "#9A8373"
        self._text = "#F5ECE4"
        self._track = "#2C1D14"
        self.redraw()

    def set_data(
        self,
        segments: list[tuple[float, str]],
        top_label: str,
        val_label: str,
        theme: dict[str, str],
    ) -> None:
        self._segments = segments
        self._top_label = top_label
        self._val_label = val_label
        self._bg = theme["card"]
        self._muted = theme["muted"]
        self._text = theme["text"]
        self._track = theme["card_hover"]
        self.configure(bg=self._bg)
        self.redraw()

    def redraw(self) -> None:
        self.delete("all")
        s = self.size
        pad = 22
        x0, y0, x1, y1 = pad, pad, s - pad, s - pad
        thickness = 22

        # Base ring track
        self.create_oval(x0, y0, x1, y1, outline=self._track, width=thickness)

        total = sum(max(0.0, v) for v, _ in self._segments)
        if total <= 0:
            self.create_oval(x0, y0, x1, y1, outline=self._track, width=thickness)
        else:
            start_deg = 90.0
            for val, color in self._segments:
                frac = max(0.0, val) / total
                extent = -360.0 * frac
                if abs(extent) >= 1.0:
                    self.create_arc(
                        x0,
                        y0,
                        x1,
                        y1,
                        start=start_deg,
                        extent=extent,
                        style=tk.ARC,
                        outline=color,
                        width=thickness,
                    )
                start_deg += extent

        cx, cy = s / 2.0, s / 2.0
        self.create_text(cx, cy - 12, text=self._top_label, fill=self._muted, font=(FONT_BODY, 8))
        self.create_text(cx, cy + 10, text=self._val_label, fill=self._text, font=(FONT_DISPLAY, 20))


class HorizontalCycleBar(ctk.CTkFrame):
    """
    Wide horizontal progress bar card matching the bottom-left 'Last Downloads' bar:
    warm copper fill sweeping left-to-right behind icon badge, title, remaining time, and controls.
    """

    def __init__(
        self,
        master,
        theme: dict[str, str],
        on_toggle_pause: Callable[[], None],
        on_reset_daily: Callable[[], None],
        **kwargs,
    ):
        super().__init__(
            master,
            fg_color=theme["card"],
            border_color=theme["border"],
            border_width=1,
            corner_radius=16,
            height=64,
            **kwargs,
        )
        self.theme = theme
        self.pack_propagate(False)
        self.grid_propagate(False)

        self.bg_canvas = tk.Canvas(self, bg=theme["card"], highlightthickness=0, bd=0)
        self.bg_canvas.place(relx=0, rely=0, relwidth=1, relheight=1)
        self._ratio = 0.0
        self.bg_canvas.bind("<Configure>", lambda _e: self._draw_progress())

        # Foreground row overlaid cleanly
        fg = ctk.CTkFrame(self, fg_color="transparent")
        fg.place(relx=0, rely=0, relwidth=1, relheight=1)

        self.badge_box = ctk.CTkLabel(
            fg,
            text="RM",
            width=40,
            height=40,
            fg_color="#F5ECE4",
            text_color="#1D130D",
            corner_radius=10,
            font=display_font(18),
        )
        self.badge_box.pack(side="left", padx=(14, 12))

        title_col = ctk.CTkFrame(fg, fg_color="transparent")
        title_col.pack(side="left")
        self.cycle_title = ctk.CTkLabel(
            title_col,
            text="ACTIVE CYCLE",
            font=display_font(17),
            text_color=theme["text"],
            anchor="w",
        )
        self.cycle_title.pack(anchor="w")
        self.cycle_tag = ctk.CTkLabel(
            title_col,
            text="Auto-Sleep Guard",
            font=body_font(10, "bold"),
            text_color=theme["text"],
            fg_color=theme["card_hover"],
            corner_radius=6,
            padx=8,
            pady=1,
        )
        self.cycle_tag.pack(anchor="w", pady=(2, 0))

        # Right side controls
        self.btn_reset = ctk.CTkButton(
            fg,
            text="✕",
            width=30,
            height=30,
            corner_radius=15,
            fg_color="#F5ECE4",
            hover_color="#FFFFFF",
            text_color="#1D130D",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=on_reset_daily,
        )
        self.btn_reset.pack(side="right", padx=(6, 14))

        self.btn_play_pause = ctk.CTkButton(
            fg,
            text="❚❚",
            width=30,
            height=30,
            corner_radius=15,
            fg_color=theme["primary"],
            hover_color=theme["primary_hover"],
            text_color="#1D130D",
            font=ctk.CTkFont(size=11, weight="bold"),
            command=on_toggle_pause,
        )
        self.btn_play_pause.pack(side="right", padx=(10, 0))

        mid_col = ctk.CTkFrame(fg, fg_color="transparent")
        mid_col.pack(side="right", padx=(12, 8))
        self.rem_lbl = ctk.CTkLabel(
            mid_col,
            text="4h 00m left",
            font=body_font(12, "bold"),
            text_color=theme["text"],
            anchor="e",
        )
        self.rem_lbl.pack(anchor="e")
        self.sub_lbl = ctk.CTkLabel(
            mid_col,
            text="0m of 240m",
            font=body_font(10),
            text_color=theme["muted"],
            anchor="e",
        )
        self.sub_lbl.pack(anchor="e")

    def set_state(self, ratio: float, remaining_txt: str, progress_txt: str, is_paused: bool, theme: dict[str, str]) -> None:
        self.theme = theme
        self._ratio = max(0.0, min(1.0, ratio))
        self.configure(fg_color=theme["card"], border_color=theme["border"])
        self.bg_canvas.configure(bg=theme["card"])
        self.cycle_title.configure(text_color=theme["text"])
        self.cycle_tag.configure(fg_color=theme["card_hover"], text_color=theme["text"])
        self.rem_lbl.configure(text=remaining_txt, text_color=theme["text"])
        self.sub_lbl.configure(text=progress_txt, text_color=theme["muted"])
        self.btn_play_pause.configure(
            text="▶" if is_paused else "❚❚",
            fg_color=theme["primary"],
            hover_color=theme["primary_hover"],
        )
        self._draw_progress()

    def _draw_progress(self) -> None:
        self.bg_canvas.delete("all")
        w = self.bg_canvas.winfo_width()
        h = self.bg_canvas.winfo_height()
        if w <= 10 or h <= 10:
            return
        fill_w = max(0, int(w * self._ratio))
        if fill_w > 6:
            # Blend primary accent toward card background for subtle progress sweep
            self.bg_canvas.create_rectangle(0, 0, fill_w, h, fill=self.theme["card_hover"], outline="")
            self.bg_canvas.create_rectangle(0, h - 4, fill_w, h, fill=self.theme["primary"], outline="")
