"""Achievement badge evaluation and unlocking for RestMode V2."""

from __future__ import annotations

from datetime import datetime, timedelta

from database.db import DatabaseManager
from database.models import ACHIEVEMENT_DEFINITIONS, AchievementStatus


class AchievementManager:
    """Evaluates unlock conditions for the 8 RestMode V2 achievement badges."""

    def __init__(self, db: DatabaseManager):
        self.db = db

    def _get_stats_snapshot(self, user_id: int, ref_dt: datetime | None = None) -> dict[str, int]:
        now = ref_dt or datetime.now()
        iso_year, iso_week, _ = now.isocalendar()
        week_start = datetime.fromisocalendar(iso_year, iso_week, 1).date()
        week_end = week_start + timedelta(days=6)

        with self.db.connect() as con:
            user = con.execute(
                "SELECT total_completed_breaks, current_streak, longest_streak FROM users WHERE id = ?",
                (user_id,),
            ).fetchone()
            total_breaks = int(user["total_completed_breaks"]) if user else 0
            best_streak = max(
                int(user["current_streak"]) if user else 0,
                int(user["longest_streak"]) if user else 0,
            )

            qual_rows = con.execute(
                "SELECT ended_at FROM break_sessions WHERE user_id = ? AND qualifying = 1",
                (user_id,),
            ).fetchall()

        early_bird = 0
        night_owl = 0
        week_breaks = 0
        for row in qual_rows:
            dt = datetime.fromisoformat(str(row["ended_at"]))
            if dt.hour < 12:
                early_bird = 1
            if dt.hour >= 20:
                night_owl = 1
            if week_start <= dt.date() <= week_end:
                week_breaks += 1

        return {
            "total_breaks": total_breaks,
            "best_streak": best_streak,
            "early_bird": early_bird,
            "night_owl": night_owl,
            "week_breaks": week_breaks,
        }

    def get_all_statuses(self, user_id: int | None = None, ref_dt: datetime | None = None) -> list[AchievementStatus]:
        uid = user_id or self.db.get_default_user_id()
        snap = self._get_stats_snapshot(uid, ref_dt=ref_dt)
        with self.db.connect() as con:
            unlocked_rows = con.execute(
                "SELECT achievement_code, unlocked_at FROM user_achievements WHERE user_id = ?",
                (uid,),
            ).fetchall()
        unlocked_map = {str(r["achievement_code"]): str(r["unlocked_at"]) for r in unlocked_rows}

        progress_map: dict[str, tuple[int, int]] = {
            "first_rest": (min(1, snap["total_breaks"]), 1),
            "consistency_king": (min(3, snap["best_streak"]), 3),
            "discipline": (min(10, snap["total_breaks"]), 10),
            "elite_rest": (min(30, snap["total_breaks"]), 30),
            "early_bird": (snap["early_bird"], 1),
            "night_owl": (snap["night_owl"], 1),
            "weekly_champion": (min(7, snap["week_breaks"]), 7),
            "rest_master": (min(100, snap["total_breaks"]), 100),
        }

        results: list[AchievementStatus] = []
        for item in ACHIEVEMENT_DEFINITIONS:
            code = str(item["code"])
            cur, target = progress_map.get(code, (0, 1))
            u_at = unlocked_map.get(code)
            results.append(
                AchievementStatus(
                    code=code,
                    name=str(item["name"]),
                    description=str(item["description"]),
                    condition_text=str(item["condition_text"]),
                    xp_reward=int(item["xp_reward"]),
                    icon_name=str(item["icon_name"]),
                    unlocked=u_at is not None,
                    unlocked_at=u_at,
                    progress_current=cur,
                    progress_target=target,
                )
            )
        return results

    def check_and_unlock(self, user_id: int | None = None, ref_dt: datetime | None = None) -> list[AchievementStatus]:
        """Unlock any newly satisfied achievements and return only newly unlocked ones."""
        uid = user_id or self.db.get_default_user_id()
        statuses = self.get_all_statuses(uid, ref_dt=ref_dt)
        now_ts = (ref_dt or datetime.now()).isoformat(timespec="seconds")
        newly_unlocked: list[AchievementStatus] = []

        with self.db.connect() as con:
            for st in statuses:
                if not st.unlocked and st.progress_current >= st.progress_target:
                    cur = con.execute(
                        """
                        INSERT OR IGNORE INTO user_achievements(user_id, achievement_code, unlocked_at)
                        VALUES (?, ?, ?)
                        """,
                        (uid, st.code, now_ts),
                    )
                    if cur.rowcount == 1:
                        st.unlocked = True
                        st.unlocked_at = now_ts
                        newly_unlocked.append(st)
        return newly_unlocked
