"""Consecutive-day rest streak tracking for RestMode V2."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta

from database.db import DatabaseManager


@dataclass(slots=True)
class StreakInfo:
    current_streak: int
    longest_streak: int
    last_break_date: str | None
    completed_today: bool


class StreakManager:
    """Calculates and persists consecutive calendar days with >= 1 qualifying break."""

    def __init__(self, db: DatabaseManager):
        self.db = db

    def get_streak_info(self, today: date | None = None, user_id: int | None = None) -> StreakInfo:
        ref = today or datetime.now().date()
        profile = self.db.get_user_profile(user_id)
        last_str = profile.last_break_date
        if not last_str:
            return StreakInfo(
                current_streak=0,
                longest_streak=profile.longest_streak,
                last_break_date=None,
                completed_today=False,
            )

        last_date = date.fromisoformat(last_str)
        delta_days = (ref - last_date).days
        if delta_days == 0:
            effective = max(1, profile.current_streak)
            completed_today = True
        elif delta_days == 1:
            effective = max(1, profile.current_streak)
            completed_today = False
        else:
            effective = 0
            completed_today = False

        return StreakInfo(
            current_streak=effective,
            longest_streak=profile.longest_streak,
            last_break_date=last_str,
            completed_today=completed_today,
        )

    def record_qualifying_break(self, break_date: date, user_id: int | None = None) -> StreakInfo:
        uid = user_id or self.db.get_default_user_id()
        profile = self.db.get_user_profile(uid)
        last_str = profile.last_break_date

        if not last_str:
            new_current = 1
        else:
            last_date = date.fromisoformat(last_str)
            diff = (break_date - last_date).days
            if diff <= 0:
                # Same day (or out-of-order past break): keep existing active streak (at least 1)
                new_current = max(1, profile.current_streak)
            elif diff == 1:
                new_current = max(1, profile.current_streak) + 1
            else:
                new_current = 1

        new_longest = max(profile.longest_streak, new_current)
        newest_date = break_date.isoformat()
        if last_str and date.fromisoformat(last_str) > break_date:
            newest_date = last_str

        with self.db.connect() as con:
            con.execute(
                """
                UPDATE users
                SET current_streak = ?, longest_streak = ?, last_break_date = ?
                WHERE id = ?
                """,
                (new_current, new_longest, newest_date, uid),
            )

        return StreakInfo(
            current_streak=new_current,
            longest_streak=new_longest,
            last_break_date=newest_date,
            completed_today=True,
        )
