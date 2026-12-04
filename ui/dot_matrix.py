"""5x7 LED dot-matrix typography and modular canvas renderers for RestMode V2."""

from __future__ import annotations

import math
import tkinter as tk

# Compact 5x7 dot-matrix bitmap font (5 columns wide, 7 rows tall)
GLYPHS_5X7: dict[str, tuple[str, ...]] = {
    "0": ("01110", "10001", "10011", "10101", "11001", "10001", "01110"),
    "1": ("00100", "01100", "00100", "00100", "00100", "00100", "01110"),
    "2": ("01110", "10001", "00001", "00110", "01000", "10000", "11111"),
    "3": ("11110", "00001", "00001", "01110", "00001", "00001", "11110"),
    "4": ("00010", "00110", "01010", "10010", "11111", "00010", "00010"),
    "5": ("11111", "10000", "11110", "00001", "00001", "10001", "01110"),
    "6": ("00110", "01000", "10000", "11110", "10001", "10001", "01110"),
    "7": ("11111", "00001", "00010", "00100", "01000", "01000", "01000"),
    "8": ("01110", "10001", "10001", "01110", "10001", "10001", "01110"),
    "9": ("01110", "10001", "10001", "01111", "00001", "00010", "01100"),
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "B": ("11110", "10001", "10001", "11110", "10001", "10001", "11110"),
    "C": ("01110", "10001", "10000", "10000", "10000", "10001", "01110"),
    "D": ("11100", "10010", "10001", "10001", "10001", "10010", "11100"),
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    "F": ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    "G": ("01110", "10001", "10000", "10111", "10001", "10001", "01110"),
    "H": ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    "I": ("01110", "00100", "00100", "00100", "00100", "00100", "01110"),
    "J": ("00111", "00010", "00010", "00010", "10010", "10010", "01100"),
    "K": ("10001", "10010", "10100", "11000", "10100", "10010", "10001"),
    "L": ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    "M": ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    "N": ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    "P": ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    "Q": ("01110", "10001", "10001", "10001", "10101", "10010", "01101"),
    "R": ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    "S": ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    "T": ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    "U": ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    "V": ("10001", "10001", "10001", "10001", "10001", "01010", "00100"),
    "W": ("10001", "10001", "10001", "10101", "10101", "11011", "10001"),
    "X": ("10001", "10001", "01010", "00100", "01010", "10001", "10001"),
    "Y": ("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
    "Z": ("11111", "00001", "00010", "00100", "01000", "10000", "11111"),
    ":": ("00000", "00100", "00100", "00000", "00100", "00100", "00000"),
    ".": ("00000", "00000", "00000", "00000", "00000", "01100", "01100"),
    "%": ("11001", "11010", "00010", "00100", "01000", "01011", "10011"),
    "+": ("00000", "00100", "00100", "11111", "00100", "00100", "00000"),
    "-": ("00000", "00000", "00000", "11111", "00000", "00000", "00000"),
    "/": ("00001", "00010", "00010", "00100", "01000", "01000", "10000"),
    "_": ("00000", "00000", "00000", "00000", "00000", "00000", "11111"),
    " ": ("00000", "00000", "00000", "00000", "00000", "00000", "00000"),
}


def draw_dot_text(
    canvas: tk.Canvas,
    x: float,
    y: float,
    text: str,
    dot_r: float = 1.35,
    pitch: float = 3.5,
    color: str = "#F2F3F5",
    char_gap: float = 4.5,
    center_x: bool = False,
) -> float:
    """Render uppercase text in crisp 5x7 dot-matrix glyphs on a tk.Canvas."""
    upper = text.upper()
    total_w = len(upper) * (5 * pitch + char_gap) - (char_gap if upper else 0)
    cursor_x = x - total_w / 2.0 if center_x else x

    for ch in upper:
        glyph = GLYPHS_5X7.get(ch, GLYPHS_5X7[" "])
        col_w = 3 * pitch if ch in (":", ".") else 5 * pitch
        offset_x = -pitch if ch in (":", ".") else 0
        for row_idx, row_str in enumerate(glyph):
            for col_idx, bit in enumerate(row_str):
                if bit == "1":
                    cx = cursor_x + offset_x + col_idx * pitch
                    cy = y + row_idx * pitch
                    canvas.create_oval(
                        cx - dot_r,
                        cy - dot_r,
                        cx + dot_r,
                        cy + dot_r,
                        fill=color,
                        outline="",
                    )
        cursor_x += col_w + char_gap
    return cursor_x


def _dot(canvas: tk.Canvas, cx: float, cy: float, r: float, color: str) -> None:
    canvas.create_oval(cx - r, cy - r, cx + r, cy + r, fill=color, outline="")


class DotBannerCanvas(tk.Canvas):
    """Header dot-matrix title canvas (`RESTMODE V2` + `DIGITAL WELLNESS MATRIX`)."""

    def __init__(self, master, bg_color: str = "#0B0C0E", accent: str = "#FF3B1D", **kwargs):
        super().__init__(master, width=320, height=54, bg=bg_color, highlightthickness=0, bd=0, **kwargs)
        self.accent = accent
        self.status_text = "All systems operational"
        self.redraw()

    def set_status(self, text: str, bg_color: str, accent: str) -> None:
        self.status_text = text
        self.accent = accent
        self.configure(bg=bg_color)
        self.redraw()

    def redraw(self) -> None:
        self.delete("all")
        draw_dot_text(self, 4, 4, "RESTMODE", dot_r=1.35, pitch=3.3, color="#F2F3F5", char_gap=5)
        draw_dot_text(self, 4, 30, "DIGITAL WELLNESS MATRIX", dot_r=0.85, pitch=2.1, color="#A8ADB8", char_gap=3)


class DotTileCanvas(tk.Canvas):
    """Base responsive canvas for Nothing-OS style dot-matrix tile graphics."""

    def __init__(self, master, bg_color: str = "#14161A", height: int = 115, **kwargs):
        super().__init__(master, height=height, bg=bg_color, highlightthickness=0, bd=0, **kwargs)
        self.bind("<Configure>", lambda _e: self.redraw())

    def redraw(self) -> None:
        pass


class DotSentinelCanvas(DotTileCanvas):
    """Tile 01: Dotted face/sentinel circle + horizontal red-orange & white waveform."""

    def __init__(self, master, **kwargs):
        super().__init__(master, height=112, **kwargs)
        self.active = True
        self.paused = False
        self.phase = 0

    def set_state(self, active: bool, paused: bool, phase: int, bg_color: str) -> None:
        self.active = active
        self.paused = paused
        self.phase = phase
        self.configure(bg=bg_color)
        self.redraw()

    def redraw(self) -> None:
        self.delete("all")
        w, h = max(160, self.winfo_width()), max(100, self.winfo_height())
        cx, cy = w / 2.0, h * 0.36
        rad = min(26.0, h * 0.24)

        # Dotted sentinel ring
        for i in range(20):
            ang = math.radians(i * 18)
            _dot(self, cx + math.cos(ang) * rad, cy + math.sin(ang) * rad, 1.35, "#D8DCE3")

        # Two red-orange eyes (dim when paused/idle)
        eye_col = "#4A4E58" if self.paused else ("#FF3B1D" if self.active else "#A64B3B")
        _dot(self, cx - rad * 0.36, cy - 2, 2.2, eye_col)
        _dot(self, cx + rad * 0.36, cy - 2, 2.2, eye_col)

        # Horizontal equalizer waveform
        cols = 23
        bar_y = h * 0.78
        spacing = min(8.5, (w - 24) / cols)
        start_x = cx - (cols - 1) * spacing / 2.0
        for c in range(cols):
            if self.paused:
                amp = 1
            elif self.active:
                amp = 1 + int(abs(math.sin((c + self.phase) * 0.65)) * 3.4)
            else:
                amp = 1 + (1 if (c + self.phase) % 5 == 0 else 0)
            col = "#FF3B1D" if (self.active and not self.paused and 5 <= c <= 11) else "#6B707B"
            for r in range(-amp, amp + 1):
                _dot(self, start_x + c * spacing, bar_y + r * 3.4, 1.25, col if r == 0 or abs(r) <= 1 else "#B5BAC4")


class DotUsageEqualizerCanvas(DotTileCanvas):
    """Tile 02: Dot-matrix hero timer + 14-column LED activity bars."""

    def __init__(self, master, **kwargs):
        super().__init__(master, height=130, **kwargs)
        self.hero_text = "00:00:00"
        self.bars: list[float] = [0.2] * 14

    def set_data(self, hero_text: str, bars: list[float], bg_color: str) -> None:
        self.hero_text = hero_text
        self.bars = bars[-14:] if len(bars) >= 14 else ([0.15] * (14 - len(bars)) + bars)
        self.configure(bg=bg_color)
        self.redraw()

    def redraw(self) -> None:
        self.delete("all")
        w, h = max(180, self.winfo_width()), max(110, self.winfo_height())

        # Hero dot-matrix time
        draw_dot_text(self, 4, 4, self.hero_text, dot_r=1.3, pitch=3.2, color="#F2F3F5", char_gap=4.5)
        self.create_text(4, 34, text="ACTIVE SESSION", fill="#7C828E", anchor="nw", font=("Consolas", 8))

        # 14 LED dot columns
        cols = 14
        max_rows = 7
        base_y = h - 8
        col_step = min(13.5, (w - 16) / cols)
        start_x = 8.0
        for c_idx, ratio in enumerate(self.bars):
            lit = max(1, min(max_rows, round(ratio * max_rows)))
            is_hot = c_idx >= cols - 3
            for r_idx in range(max_rows):
                if r_idx < lit:
                    col = "#FF3B1D" if is_hot else "#E5E7EB"
                else:
                    col = "#242730"
                _dot(self, start_x + c_idx * col_step, base_y - r_idx * 6.2, 2.0, col)


class DotRingGaugeCanvas(DotTileCanvas):
    """Tile 03: Dual concentric segmented dot-matrix ring gauge with center dot %."""

    def __init__(self, master, **kwargs):
        super().__init__(master, height=124, **kwargs)
        self.ratio = 0.0
        self.center_num = "0%"
        self.center_sub = "LIMIT"

    def set_data(self, ratio: float, center_num: str, center_sub: str, bg_color: str) -> None:
        self.ratio = max(0.0, min(1.0, ratio))
        self.center_num = center_num
        self.center_sub = center_sub
        self.configure(bg=bg_color)
        self.redraw()

    def redraw(self) -> None:
        self.delete("all")
        w, h = max(120, self.winfo_width()), max(110, self.winfo_height())
        cx, cy = w / 2.0, h / 2.0
        r_outer = min(w, h) * 0.42
        r_inner = r_outer * 0.78

        total_outer = 32
        lit_outer = round(self.ratio * total_outer)
        for i in range(total_outer):
            ang = math.radians(-90 + i * (360.0 / total_outer))
            col = "#FF3B1D" if (i < lit_outer and i >= max(0, lit_outer - 5)) else ("#F2F3F5" if i < lit_outer else "#2B2F3A")
            _dot(self, cx + math.cos(ang) * r_outer, cy + math.sin(ang) * r_outer, 1.85, col)

        total_inner = 24
        lit_inner = round(self.ratio * total_inner)
        for i in range(total_inner):
            ang = math.radians(-90 + i * (360.0 / total_inner))
            col = "#FF6A3D" if i < lit_inner else "#22252E"
            _dot(self, cx + math.cos(ang) * r_inner, cy + math.sin(ang) * r_inner, 1.35, col)

        draw_dot_text(self, cx, cy - 11, self.center_num, dot_r=1.15, pitch=2.8, color="#F2F3F5", char_gap=3.5, center_x=True)
        self.create_text(cx, cy + 16, text=self.center_sub, fill="#7C828E", font=("Consolas", 8))


class DotLaptopSleepCanvas(DotTileCanvas):
    """Tile 04: Dotted laptop/sleep silhouette with glowing red-orange status beacon."""

    def __init__(self, master, **kwargs):
        super().__init__(master, height=90, **kwargs)
        self.armed = True

    def set_state(self, armed: bool, bg_color: str) -> None:
        self.armed = armed
        self.configure(bg=bg_color)
        self.redraw()

    def redraw(self) -> None:
        self.delete("all")
        w, h = max(160, self.winfo_width()), max(80, self.winfo_height())
        cx, cy = w / 2.0, h * 0.50

        # Dotted laptop screen outline
        sw, sh = min(116.0, w * 0.62), 44.0
        x0, y0 = cx - sw / 2.0, cy - sh / 2.0 - 4
        steps_x = 18
        steps_y = 7
        for i in range(steps_x + 1):
            px = x0 + (i / steps_x) * sw
            _dot(self, px, y0, 1.35, "#9EA4B0")
            _dot(self, px, y0 + sh, 1.35, "#C8CDD6")
        for j in range(1, steps_y):
            py = y0 + (j / steps_y) * sh
            _dot(self, x0, py, 1.35, "#9EA4B0")
            _dot(self, x0 + sw, py, 1.35, "#9EA4B0")

        # Dotted base deck
        base_w = sw + 22
        for i in range(22):
            bx = cx - base_w / 2.0 + (i / 21.0) * base_w
            _dot(self, bx, y0 + sh + 7, 1.45, "#D8DCE3")

        # Crescent dot moon inside screen + glowing red-orange sleep LED on corner
        for ang_deg in range(40, 260, 22):
            ang = math.radians(ang_deg)
            _dot(self, cx + math.cos(ang) * 10, y0 + sh / 2 + math.sin(ang) * 10, 1.35, "#F2F3F5")
        led_col = "#FF3B1D" if self.armed else "#4E535E"
        _dot(self, x0 + sw - 10, y0 + 8, 2.5, led_col)


class DotCycleStepperCanvas(DotTileCanvas):
    """Tile 05: Tilted dot-matrix capsule + 4-node cycle progress stepper."""

    def __init__(self, master, **kwargs):
        super().__init__(master, height=118, **kwargs)
        self.stage = 0  # 0=Active, 1=Warn, 2=Sleep, 3=30m Rest

    def set_stage(self, stage: int, bg_color: str) -> None:
        self.stage = max(0, min(3, stage))
        self.configure(bg=bg_color)
        self.redraw()

    def redraw(self) -> None:
        self.delete("all")
        w, h = max(180, self.winfo_width()), max(110, self.winfo_height())
        cx, cy = w * 0.52, h * 0.34

        # Tilted dot-matrix capsule (45 deg)
        cos_a, sin_a = math.cos(-0.65), math.sin(-0.65)
        for gx in range(-9, 10):
            for gy in range(-4, 5):
                # Capsule mask
                if abs(gx) <= 5 or ((abs(gx) - 5) ** 2 + gy ** 2 <= 16):
                    rx = cx + (gx * 3.3 * cos_a - gy * 3.3 * sin_a)
                    ry = cy + (gx * 3.3 * sin_a + gy * 3.3 * cos_a)
                    col = "#FF3B1D" if gx < 0 else "#E5E7EB"
                    if (gx + gy) % 2 == 0 or abs(gx) >= 7:
                        _dot(self, rx, ry, 1.25, col)

        # 4-node horizontal stepper
        ny = h * 0.80
        nx0, nx1 = 22.0, w - 22.0
        self.create_line(nx0, ny, nx1, ny, fill="#30343E", width=2)
        for idx in range(4):
            nx = nx0 + (idx / 3.0) * (nx1 - nx0)
            if idx <= self.stage:
                self.create_oval(nx - 9, ny - 9, nx + 9, ny + 9, fill="#FF3B1D", outline="")
                self.create_line(nx - 4, ny, nx - 1, ny + 3, nx + 4, ny - 3, fill="#FFFFFF", width=1.8)
            else:
                self.create_oval(nx - 8, ny - 8, nx + 8, ny + 8, fill="#14161A", outline="#5A606D", width=1.5)


class DotPulseWaveCanvas(DotTileCanvas):
    """Tile 06: ECG dot-matrix input activity pulse waveform."""

    def __init__(self, master, **kwargs):
        super().__init__(master, height=92, **kwargs)
        self.active = True
        self.phase = 0

    def set_state(self, active: bool, phase: int, bg_color: str) -> None:
        self.active = active
        self.phase = phase
        self.configure(bg=bg_color)
        self.redraw()

    def redraw(self) -> None:
        self.delete("all")
        w, h = max(160, self.winfo_width()), max(80, self.winfo_height())
        mid_y = h * 0.54
        cols = 30
        step_x = (w - 16) / max(1, cols - 1)

        pattern = [0, 0, 1, -1, 0, -3, 12, -16, 8, -3, 0, 2, 0, 0, 0, 0, -2, 8, -11, 5, 0, 0, 1, -1, 0, 0, 0, 0, 0, 0]
        for i in range(cols):
            x = 8 + i * step_x
            if self.active:
                val = pattern[(i + self.phase) % len(pattern)]
                is_spike = abs(val) >= 6
            else:
                val = 0
                is_spike = False
            y = mid_y + val * 1.45
            col = "#FF3B1D" if is_spike else ("#E5E7EB" if self.active else "#4A4E58")
            _dot(self, x, y, 1.75 if is_spike else 1.4, col)
            if is_spike:
                _dot(self, x, mid_y + val * 0.7, 1.2, "#FF6A3D")


class DotStreakRadarCanvas(DotTileCanvas):
    """Tile 07: Concentric dotted radar ring + dotted leaf/flame emblem."""

    def __init__(self, master, **kwargs):
        super().__init__(master, height=110, **kwargs)
        self.streak = 0

    def set_streak(self, streak: int, bg_color: str) -> None:
        self.streak = streak
        self.configure(bg=bg_color)
        self.redraw()

    def redraw(self) -> None:
        self.delete("all")
        w, h = max(140, self.winfo_width()), max(95, self.winfo_height())
        cx, cy = w / 2.0, h / 2.0
        r1 = min(w, h) * 0.42
        r2 = r1 * 0.72

        lit_count = min(28, max(3, self.streak * 4)) if self.streak > 0 else 4
        for i in range(28):
            ang = math.radians(-90 + i * (360.0 / 28))
            col = "#FF3B1D" if i < lit_count and self.streak > 0 else "#4F5460"
            _dot(self, cx + math.cos(ang) * r1, cy + math.sin(ang) * r1, 1.4, col)
        for i in range(20):
            ang = math.radians(i * (360.0 / 20))
            _dot(self, cx + math.cos(ang) * r2, cy + math.sin(ang) * r2, 1.15, "#8E94A0")

        # Dotted leaf / streak flame in center
        for dy in range(-10, 12, 4):
            span = max(2, 10 - abs(dy))
            _dot(self, cx - span * 0.65, cy + dy, 1.25, "#D8DCE3")
            _dot(self, cx + span * 0.65, cy + dy, 1.25, "#D8DCE3")
        _dot(self, cx, cy, 2.0, "#FF3B1D" if self.streak > 0 else "#6B707B")


class DotTrendCanvas(DotTileCanvas):
    """Tile 09: Dotted analytics line chart with glowing red-orange highlight point."""

    def __init__(self, master, **kwargs):
        super().__init__(master, height=84, **kwargs)
        self.points: list[float] = [0.2, 0.35, 0.3, 0.5, 0.45, 0.7, 0.62]

    def set_points(self, pts: list[float], bg_color: str) -> None:
        self.points = pts if len(pts) >= 2 else [0.1, 0.2]
        self.configure(bg=bg_color)
        self.redraw()

    def redraw(self) -> None:
        self.delete("all")
        w, h = max(160, self.winfo_width()), max(70, self.winfo_height())
        max_v = max(self.points + [1.0])
        pad_x, pad_y = 12.0, 14.0
        n = len(self.points)
        coords = []
        for i, v in enumerate(self.points):
            x = pad_x + (i / max(1, n - 1)) * (w - 2 * pad_x)
            y = h - pad_y - (v / max_v) * (h - 2 * pad_y)
            coords.append((x, y))

        # Interpolate intermediate dots between points
        for i in range(len(coords) - 1):
            x0, y0 = coords[i]
            x1, y1 = coords[i + 1]
            for s in range(6):
                t = s / 6.0
                _dot(self, x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, 1.3, "#9BA1AE")
        for x, y in coords[:-1]:
            _dot(self, x, y, 2.0, "#F2F3F5")

        # Glowing red-orange last/peak target dot
        lx, ly = coords[-1]
        self.create_oval(lx - 6, ly - 6, lx + 6, ly + 6, outline="#FF3B1D", width=1.8)
        _dot(self, lx, ly, 2.6, "#FF3B1D")


class DotRippleDialCanvas(DotTileCanvas):
    """Tile 10: Concentric dot-matrix ripple dial for Quick Controls."""

    def __init__(self, master, **kwargs):
        super().__init__(master, height=96, **kwargs)
        self.active = True

    def set_state(self, active: bool, bg_color: str) -> None:
        self.active = active
        self.configure(bg=bg_color)
        self.redraw()

    def redraw(self) -> None:
        self.delete("all")
        w, h = max(140, self.winfo_width()), max(85, self.winfo_height())
        cx, cy = w / 2.0, h / 2.0
        max_r = min(w, h) * 0.44
        for ring_idx, count in ((1, 8), (2, 14), (3, 20), (4, 26)):
            rr = max_r * (ring_idx / 4.0)
            col = "#D8DCE3" if ring_idx <= 2 else "#7A808C"
            for i in range(count):
                ang = math.radians(i * (360.0 / count))
                _dot(self, cx + math.cos(ang) * rr, cy + math.sin(ang) * rr, 1.35, col)
        _dot(self, cx, cy, 4.2, "#FF3B1D" if self.active else "#5A606D")


class DotGameZoneCanvas(DotTileCanvas):
    """Tile 11: Pixel-dot rocket & achievement targets with red-orange laser trail."""

    def __init__(self, master, **kwargs):
        super().__init__(master, height=96, **kwargs)
        self.unlocked_count = 0

    def set_unlocked(self, count: int, bg_color: str) -> None:
        self.unlocked_count = count
        self.configure(bg=bg_color)
        self.redraw()

    def redraw(self) -> None:
        self.delete("all")
        w, h = max(160, self.winfo_width()), max(85, self.winfo_height())

        # Pixel rocket on left
        ship = ("  1  ", "  1  ", " 111 ", "11111", "1 1 1")
        sx, sy = w * 0.24, h * 0.34
        for r, row in enumerate(ship):
            for c, bit in enumerate(row):
                if bit == "1":
                    _dot(self, sx + c * 4.2, sy + r * 4.2, 1.5, "#F2F3F5")

        # Target badge invaders on right
        targets = [(w * 0.64, h * 0.22), (w * 0.78, h * 0.22), (w * 0.71, h * 0.42)]
        for idx, (tx, ty) in enumerate(targets):
            col = "#FF3B1D" if idx < self.unlocked_count else "#D8DCE3"
            for dx, dy in ((0, -4), (-5, 0), (0, 0), (5, 0), (-3, 4), (3, 4)):
                _dot(self, tx + dx, ty + dy, 1.4, col)

        # Red-orange laser dots shooting upward
        lx = w * 0.71
        for k in range(3):
            _dot(self, lx, h * 0.62 + k * 9, 1.6, "#FF3B1D")


class DotWireframeCubeCanvas(DotTileCanvas):
    """Tile 12: Viewfinder corner brackets + 3D isometric dotted wireframe cube."""

    def __init__(self, master, **kwargs):
        super().__init__(master, height=96, **kwargs)

    def redraw(self) -> None:
        self.delete("all")
        w, h = max(160, self.winfo_width()), max(85, self.winfo_height())

        # Corner viewfinder brackets [ ]
        bx0, by0, bx1, by1 = 14, 10, w - 14, h - 10
        bl = 14
        for x, y, dx, dy in (
            (bx0, by0, bl, bl),
            (bx1, by0, -bl, bl),
            (bx0, by1, bl, -bl),
            (bx1, by1, -bl, -bl),
        ):
            self.create_line(x, y, x + dx, y, fill="#D8DCE3", width=1.8)
            self.create_line(x, y, x, y + dy, fill="#D8DCE3", width=1.8)

        # 3D isometric dotted cube
        cx, cy = w / 2.0, h / 2.0
        s = min(22.0, h * 0.24)
        dx, dy = s * 0.86, s * 0.5
        pts = [
            (cx, cy - s),
            (cx + dx, cy - dy),
            (cx + dx, cy + dy),
            (cx, cy + s),
            (cx - dx, cy + dy),
            (cx - dx, cy - dy),
            (cx, cy),
        ]
        edges = [(0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (5, 0), (5, 6), (1, 6), (6, 3)]
        for a, b in edges:
            x0, y0 = pts[a]
            x1, y1 = pts[b]
            for t_i in range(6):
                t = t_i / 5.0
                _dot(self, x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, 1.25, "#D8DCE3")


class DotLedProgressCanvas(DotTileCanvas):
    """Discrete LED dot-matrix horizontal progress bar (replaces chunky CTkProgressBar)."""

    def __init__(self, master, dots: int = 20, height: int = 16, **kwargs):
        super().__init__(master, height=height, **kwargs)
        self.dots = dots
        self.ratio = 0.0
        self.active_color = "#FF3B1D"

    def set_progress(self, ratio: float, active_color: str = "#FF3B1D", bg_color: str = "#14161A") -> None:
        self.ratio = max(0.0, min(1.0, float(ratio)))
        self.active_color = active_color
        self.configure(bg=bg_color)
        self.redraw()

    def redraw(self) -> None:
        self.delete("all")
        w = max(80, self.winfo_width())
        h = max(12, self.winfo_height())
        cy = h / 2.0
        n = max(6, self.dots)
        pad_x = 6.0
        step = (w - 2 * pad_x) / max(1, n - 1)
        dot_r = min(2.8, max(1.7, step * 0.28))
        lit = round(self.ratio * n)
        for i in range(n):
            cx = pad_x + i * step
            col = self.active_color if i < lit else "#282C35"
            _dot(self, cx, cy, dot_r, col)


class DotHeroTextCanvas(DotTileCanvas):
    """Compact single-line 5x7 dot-matrix readout for KPI & rank headers."""

    def __init__(self, master, height: int = 30, dot_r: float = 1.25, pitch: float = 3.0, **kwargs):
        super().__init__(master, height=height, **kwargs)
        self.text = "0"
        self.color = "#F2F3F5"
        self.dot_r = dot_r
        self.pitch = pitch

    def set_text(self, text: str, color: str = "#F2F3F5", bg_color: str = "#14161A") -> None:
        self.text = text
        self.color = color
        self.configure(bg=bg_color)
        self.redraw()

    def redraw(self) -> None:
        self.delete("all")
        draw_dot_text(self, 2, 4, self.text, dot_r=self.dot_r, pitch=self.pitch, color=self.color, char_gap=4.0)

