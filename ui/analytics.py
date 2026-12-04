"""Statistics & Analytics screen in Espresso-Copper Launcher aesthetic."""

from __future__ import annotations

import customtkinter as ctk
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

from core.statistics_manager import StatisticsManager
from core.streak_manager import StreakManager
from ui.espresso_widgets import ThickSegmentedDonut
from ui.fonts import FONT_BODY, FONT_DISPLAY, body_font, display_font


def _fmt_duration(seconds: float) -> str:
    mins = max(0, int(round(seconds / 60)))
    h, m = divmod(mins, 60)
    return f"{h}h {m:02d}m" if h else f"{m}m"


class AnalyticsView(ctk.CTkScrollableFrame):
    """Statistics screen with warm espresso KPI rows, segmented donut, and Matplotlib charts."""

    def __init__(
        self,
        master,
        theme: dict[str, str],
        stats_mgr: StatisticsManager,
        streak_mgr: StreakManager,
        **kwargs,
    ):
        super().__init__(master, fg_color=theme["bg"], **kwargs)
        self.theme = theme
        self.stats_mgr = stats_mgr
        self.streak_mgr = streak_mgr
        self._kpi_rows: list[tuple[ctk.CTkFrame, ctk.CTkLabel, ctk.CTkLabel, ctk.CTkLabel, ctk.CTkLabel]] = []
        self._mini_pills: list[tuple[ctk.CTkLabel, ctk.CTkLabel, str]] = []

        hdr = ctk.CTkFrame(self, fg_color="transparent")
        hdr.pack(fill="x", pady=(0, 12))
        self.hdr_title = ctk.CTkLabel(
            hdr,
            text="Statistics & Analytics",
            font=display_font(28),
            text_color=theme["text"],
        )
        self.hdr_title.pack(side="left")
        self.btn_refresh = ctk.CTkButton(
            hdr,
            text="Refresh Charts >",
            width=142,
            height=30,
            corner_radius=15,
            fg_color=theme["primary"],
            hover_color=theme["primary_hover"],
            text_color="#1D130D",
            font=body_font(11, "bold"),
            command=self.refresh,
        )
        self.btn_refresh.pack(side="right")

        # Top Bento Row: Left Summary Rows + Right Donut Card
        top_grid = ctk.CTkFrame(self, fg_color="transparent")
        top_grid.pack(fill="x", pady=(0, 14))
        top_grid.grid_columnconfigure(0, weight=13)
        top_grid.grid_columnconfigure(1, weight=9)

        left_rows = ctk.CTkFrame(top_grid, fg_color="transparent")
        left_rows.grid(row=0, column=0, sticky="nsew", padx=(0, 14))

        self.row_active = self._make_kpi_row(left_rows, "⏱", "Total Active Usage", "0m", "All tracked interaction")
        self.row_breaks = self._make_kpi_row(left_rows, "☾", "Completed Breaks", "0", "30-minute qualifying rests")
        self.row_rest = self._make_kpi_row(left_rows, "★", "Total Rest Duration", "0m", "Cumulative recovery time")

        self.donut_card = ctk.CTkFrame(
            top_grid,
            fg_color=theme["card"],
            border_color=theme["border"],
            border_width=1,
            corner_radius=20,
        )
        self.donut_card.grid(row=0, column=1, sticky="nsew")

        self.donut = ThickSegmentedDonut(self.donut_card, bg_color=theme["card"], size=150)
        self.donut.pack(pady=(12, 4))

        mini_row = ctk.CTkFrame(self.donut_card, fg_color="transparent")
        mini_row.pack(fill="x", padx=14, pady=(0, 12))
        mini_row.grid_columnconfigure((0, 1, 2), weight=1)
        self.lbl_cur_streak = self._mini_pill(mini_row, 0, "Cur Streak", "0d", "primary")
        self.lbl_best_streak = self._mini_pill(mini_row, 1, "Best Streak", "0d", "text")
        self.lbl_avg_sess = self._mini_pill(mini_row, 2, "Avg Session", "0m", "card_hover")

        # Bottom Matplotlib Charts Card
        self.chart_card = ctk.CTkFrame(
            self,
            fg_color=theme["card"],
            border_color=theme["border"],
            border_width=1,
            corner_radius=20,
        )
        self.chart_card.pack(fill="both", expand=True, pady=(0, 8))

        self.figure = Figure(figsize=(9.5, 5.2), dpi=100, facecolor=theme["card"])
        self.canvas = FigureCanvasTkAgg(self.figure, master=self.chart_card)
        self.canvas.get_tk_widget().pack(fill="both", expand=True, padx=14, pady=14)

    def _make_kpi_row(self, parent, icon: str, title: str, val: str, sub: str) -> ctk.CTkLabel:
        row = ctk.CTkFrame(
            parent,
            fg_color=self.theme["card"],
            border_color=self.theme["border"],
            border_width=1,
            corner_radius=16,
            height=66,
        )
        row.pack(fill="x", pady=(0, 10))
        row.pack_propagate(False)

        ico = ctk.CTkLabel(
            row,
            text=icon,
            width=42,
            height=42,
            corner_radius=12,
            fg_color=self.theme["card_hover"],
            text_color=self.theme["primary"],
            font=ctk.CTkFont(size=16, weight="bold"),
        )
        ico.pack(side="left", padx=(14, 14))

        mid = ctk.CTkFrame(row, fg_color="transparent")
        mid.pack(side="left", fill="both", expand=True, pady=10)
        t_lbl = ctk.CTkLabel(mid, text=title, font=body_font(13, "bold"), text_color=self.theme["text"], anchor="w")
        t_lbl.pack(fill="x")
        s_lbl = ctk.CTkLabel(mid, text=sub, font=body_font(10), text_color=self.theme["muted"], anchor="w")
        s_lbl.pack(fill="x")

        v_lbl = ctk.CTkLabel(
            row,
            text=val,
            font=display_font(26),
            text_color=self.theme["secondary"],
        )
        v_lbl.pack(side="right", padx=18)
        self._kpi_rows.append((row, ico, t_lbl, s_lbl, v_lbl))
        return v_lbl

    def _mini_pill(self, parent, col: int, title: str, val: str, color_role: str) -> ctk.CTkLabel:
        box = ctk.CTkFrame(parent, fg_color="transparent")
        box.grid(row=0, column=col)
        bg = self.theme[color_role]
        fg = self.theme["text"] if color_role == "card_hover" else self.theme["bg_secondary"]
        v = ctk.CTkLabel(
            box,
            text=val,
            width=54,
            height=30,
            corner_radius=15,
            fg_color=bg,
            text_color=fg,
            font=body_font(11, "bold"),
        )
        v.pack(pady=(0, 2))
        cap = ctk.CTkLabel(box, text=title, font=body_font(10), text_color=self.theme["muted"])
        cap.pack()
        self._mini_pills.append((v, cap, color_role))
        return v

    def refresh(self) -> None:
        summary = self.stats_mgr.get_summary()
        streak = self.streak_mgr.get_streak_info()
        daily = self.stats_mgr.get_daily_series(days=7)
        weekly = self.stats_mgr.get_weekly_series(weeks=4)

        self.row_active.configure(text=_fmt_duration(summary.total_active_seconds))
        self.row_breaks.configure(text=str(summary.total_completed_breaks))
        self.row_rest.configure(text=_fmt_duration(summary.total_rest_seconds))
        self.lbl_cur_streak.configure(text=f"{streak.current_streak}d")
        self.lbl_best_streak.configure(text=f"{streak.longest_streak}d")
        self.lbl_avg_sess.configure(text=_fmt_duration(summary.avg_session_seconds))

        self.donut.set_data(
            [
                (max(0.1, summary.total_active_seconds / 3600.0), self.theme["primary"]),
                (max(0.1, summary.total_rest_seconds / 3600.0), self.theme["secondary"]),
                (max(0.1, summary.avg_session_seconds / 3600.0), self.theme["border"]),
            ],
            top_label="Today Active",
            val_label=_fmt_duration(summary.today_active_seconds),
            theme=self.theme,
        )
        self._render_charts(daily, weekly)

    def _style_axis(self, ax, title: str, ylabel: str) -> None:
        ax.set_facecolor(self.theme["bg_secondary"])
        ax.set_title(title, color=self.theme["text"], fontsize=13, fontfamily=FONT_DISPLAY, pad=8, loc="left")
        ax.set_ylabel(ylabel, color=self.theme["muted"], fontsize=8.5, fontfamily=FONT_BODY)
        ax.tick_params(colors=self.theme["muted"], labelsize=8.5)
        for spine in ("top", "right"):
            ax.spines[spine].set_visible(False)
        for spine in ("bottom", "left"):
            ax.spines[spine].set_color(self.theme["border"])
        ax.grid(axis="y", color=self.theme["border"], linestyle="--", alpha=0.55)
        ax.set_axisbelow(True)

    def _render_charts(self, daily: list[dict], weekly: list[dict]) -> None:
        self.figure.clear()
        self.figure.set_facecolor(self.theme["card"])

        ax1 = self.figure.add_subplot(2, 2, 1)
        ax2 = self.figure.add_subplot(2, 2, 2)
        ax3 = self.figure.add_subplot(2, 1, 2)

        d_labels = [d["label"] for d in daily]
        d_hours = [round(d["active_hours"], 2) for d in daily]
        colors = [self.theme["primary"] if i == len(daily) - 1 else self.theme["muted"] for i in range(len(daily))]
        ax1.bar(d_labels, d_hours, color=colors, width=0.52, zorder=3)
        self._style_axis(ax1, "Daily Active Usage (Last 7 Days)", "Hours")

        w_labels = [w["label"] for w in weekly]
        w_hours = [round(w["active_hours"], 2) for w in weekly]
        ax2.bar(w_labels, w_hours, color=self.theme["secondary"], width=0.48, zorder=3)
        self._style_axis(ax2, "Weekly Active Usage (4 Weeks)", "Hours")

        xp_vals = [d["xp_earned"] for d in daily]
        ax3.plot(d_labels, xp_vals, color=self.theme["primary"], marker="o", linewidth=2.5, markersize=6, zorder=4)
        ax3.fill_between(range(len(d_labels)), xp_vals, color=self.theme["primary"], alpha=0.16, zorder=2)
        self._style_axis(ax3, "XP Earned Over Time (Last 7 Days)", "XP")

        self.figure.tight_layout(pad=2.0)
        self.canvas.draw_idle()

    def apply_theme(self, theme: dict[str, str]) -> None:
        self.theme = theme
        self.configure(fg_color=theme["bg"])
        self.hdr_title.configure(text_color=theme["text"])
        self.btn_refresh.configure(fg_color=theme["primary"], hover_color=theme["primary_hover"], text_color=theme["bg_secondary"])
        for row, ico, t_lbl, s_lbl, v_lbl in self._kpi_rows:
            row.configure(fg_color=theme["card"], border_color=theme["border"])
            ico.configure(fg_color=theme["card_hover"], text_color=theme["primary"])
            t_lbl.configure(text_color=theme["text"])
            s_lbl.configure(text_color=theme["muted"])
            v_lbl.configure(text_color=theme["secondary"])
        for v_pill, cap, role in self._mini_pills:
            fg = theme["text"] if role == "card_hover" else theme["bg_secondary"]
            v_pill.configure(fg_color=theme[role], text_color=fg)
            cap.configure(text_color=theme["muted"])
        self.donut_card.configure(fg_color=theme["card"], border_color=theme["border"])
        self.chart_card.configure(fg_color=theme["card"], border_color=theme["border"])
        self.refresh()
