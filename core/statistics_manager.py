"""Statistics aggregation and CSV export for RestMode V2."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from database.db import DatabaseManager


@dataclass(slots=True)
class SummaryStatistics:
    total_active_seconds: float
    total_rest_seconds: float
    total_completed_breaks: int
    avg_session_seconds: float
    today_active_seconds: float
    today_rest_seconds: float
    today_xp: int


class StatisticsManager:
    """Queries SQLite for analytics charts, KPI summaries, and CSV data export."""

    def __init__(self, db: DatabaseManager):
        self.db = db

    def get_summary(self, user_id: int | None = None, today: date | None = None) -> SummaryStatistics:
        uid = user_id or self.db.get_default_user_id()
        ref = (today or datetime.now().date()).isoformat()
        profile = self.db.get_user_profile(uid)
        with self.db.connect() as con:
            sess = con.execute(
                "SELECT AVG(active_seconds) AS avg_s FROM usage_sessions WHERE user_id = ? AND active_seconds > 0",
                (uid,),
            ).fetchone()
            today_row = con.execute(
                "SELECT active_seconds, rest_seconds, xp_earned FROM daily_statistics WHERE user_id = ? AND date = ?",
                (uid, ref),
            ).fetchone()

        avg_s = float(sess["avg_s"]) if sess and sess["avg_s"] is not None else 0.0
        return SummaryStatistics(
            total_active_seconds=profile.total_active_seconds,
            total_rest_seconds=profile.total_rest_seconds,
            total_completed_breaks=profile.total_completed_breaks,
            avg_session_seconds=avg_s,
            today_active_seconds=float(today_row["active_seconds"]) if today_row else 0.0,
            today_rest_seconds=float(today_row["rest_seconds"]) if today_row else 0.0,
            today_xp=int(today_row["xp_earned"]) if today_row else 0,
        )

    def get_daily_series(
        self, days: int = 7, user_id: int | None = None, today: date | None = None
    ) -> list[dict[str, Any]]:
        uid = user_id or self.db.get_default_user_id()
        ref = today or datetime.now().date()
        start_str = (ref - timedelta(days=days - 1)).isoformat()
        with self.db.connect() as con:
            rows = con.execute(
                """
                SELECT date, active_seconds, rest_seconds, completed_breaks, xp_earned
                FROM daily_statistics
                WHERE user_id = ? AND date >= ?
                """,
                (uid, start_str),
            ).fetchall()
        by_date = {str(r["date"]): dict(r) for r in rows}

        series: list[dict[str, Any]] = []
        for offset in range(days - 1, -1, -1):
            d = ref - timedelta(days=offset)
            ds = d.isoformat()
            rec = by_date.get(ds, {})
            series.append(
                {
                    "date": ds,
                    "label": "Today" if offset == 0 else d.strftime("%a"),
                    "short_date": d.strftime("%d %b"),
                    "active_hours": float(rec.get("active_seconds", 0.0)) / 3600.0,
                    "rest_minutes": float(rec.get("rest_seconds", 0.0)) / 60.0,
                    "completed_breaks": int(rec.get("completed_breaks", 0)),
                    "xp_earned": int(rec.get("xp_earned", 0)),
                }
            )
        return series

    def get_weekly_series(
        self, weeks: int = 4, user_id: int | None = None, today: date | None = None
    ) -> list[dict[str, Any]]:
        daily = self.get_daily_series(days=weeks * 7, user_id=user_id, today=today)
        result: list[dict[str, Any]] = []
        for idx in range(weeks):
            chunk = daily[idx * 7 : (idx + 1) * 7]
            if not chunk:
                continue
            label = "This Wk" if idx == weeks - 1 else f"W-{weeks - 1 - idx}"
            result.append(
                {
                    "label": label,
                    "active_hours": sum(d["active_hours"] for d in chunk),
                    "completed_breaks": sum(d["completed_breaks"] for d in chunk),
                    "xp_earned": sum(d["xp_earned"] for d in chunk),
                }
            )
        return result

    def export_to_csv(self, output_dir: Path | str, user_id: int | None = None) -> list[Path]:
        """Export daily_statistics, break_sessions, sleep_events, and xp_transactions to CSV files."""
        uid = user_id or self.db.get_default_user_id()
        out = Path(output_dir)
        out.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        exported: list[Path] = []

        tables = [
            ("daily_statistics", "SELECT date, active_seconds, rest_seconds, completed_breaks, xp_earned FROM daily_statistics WHERE user_id = ? ORDER BY date"),
            ("break_sessions", "SELECT id, started_at, ended_at, target_minutes, actual_seconds, qualifying, trigger_type FROM break_sessions WHERE user_id = ? ORDER BY id"),
            ("sleep_events", "SELECT id, event_type, created_at, details, duration_seconds FROM sleep_events WHERE user_id = ? ORDER BY id"),
            ("xp_transactions", "SELECT id, amount, reason, created_at FROM xp_transactions WHERE user_id = ? ORDER BY id"),
        ]

        with self.db.connect() as con:
            for name, query in tables:
                rows = con.execute(query, (uid,)).fetchall()
                fpath = out / f"restmode_{name}_{stamp}.csv"
                with fpath.open("w", newline="", encoding="utf-8") as f:
                    writer = csv.writer(f)
                    if rows:
                        writer.writerow(rows[0].keys())
                        for r in rows:
                            writer.writerow([r[k] for k in r.keys()])
                    else:
                        writer.writerow(["empty"])
                exported.append(fpath)
        return exported
