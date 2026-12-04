"""XP, leveling, and duplicate-proof break reward engine for RestMode V2."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from core.achievement_manager import AchievementManager
from core.streak_manager import StreakInfo, StreakManager
from database.db import DatabaseManager
from database.models import LEVEL_THRESHOLDS, AchievementStatus

QUALIFYING_REST_SECONDS = 30 * 60


@dataclass(slots=True)
class LevelProgress:
    level: int
    title: str
    total_xp: int
    level_min_xp: int
    next_level_xp: int | None
    xp_in_level: int
    xp_needed_for_next: int
    progress_ratio: float


@dataclass
class BreakRewardOutcome:
    qualifying: bool
    break_id: int | None
    xp_earned: int
    xp_breakdown: list[tuple[str, int]] = field(default_factory=list)
    old_level: int = 1
    new_level: int = 1
    new_title: str = "Beginner"
    leveled_up: bool = False
    unlocked_achievements: list[AchievementStatus] = field(default_factory=list)
    streak: StreakInfo | None = None


def compute_level_progress(xp: int) -> LevelProgress:
    safe_xp = max(0, int(xp))
    current_lvl, current_title, current_min = LEVEL_THRESHOLDS[0]
    next_min: int | None = None

    for idx, (lvl, title, min_xp) in enumerate(LEVEL_THRESHOLDS):
        if safe_xp >= min_xp:
            current_lvl = lvl
            current_title = title
            current_min = min_xp
            next_min = LEVEL_THRESHOLDS[idx + 1][2] if idx + 1 < len(LEVEL_THRESHOLDS) else None

    if next_min is None:
        return LevelProgress(
            level=current_lvl,
            title=current_title,
            total_xp=safe_xp,
            level_min_xp=current_min,
            next_level_xp=None,
            xp_in_level=safe_xp - current_min,
            xp_needed_for_next=0,
            progress_ratio=1.0,
        )

    span = max(1, next_min - current_min)
    in_lvl = safe_xp - current_min
    return LevelProgress(
        level=current_lvl,
        title=current_title,
        total_xp=safe_xp,
        level_min_xp=current_min,
        next_level_xp=next_min,
        xp_in_level=in_lvl,
        xp_needed_for_next=max(0, next_min - safe_xp),
        progress_ratio=min(1.0, in_lvl / span),
    )


class RewardEngine:
    """Awards XP, handles leveling, prevents duplicate rewards, and triggers achievements."""

    def __init__(self, db: DatabaseManager):
        self.db = db
        self.streak_manager = StreakManager(db)
        self.achievement_manager = AchievementManager(db)

    def get_level_progress(self, user_id: int | None = None) -> LevelProgress:
        profile = self.db.get_user_profile(user_id)
        return compute_level_progress(profile.xp)

    def award_xp_idempotent(
        self,
        amount: int,
        reason: str,
        idempotency_key: str,
        award_date: date | None = None,
        user_id: int | None = None,
    ) -> int:
        """Grant XP exactly once per unique idempotency_key. Returns actual XP granted (0 if duplicate)."""
        if amount <= 0:
            return 0
        uid = user_id or self.db.get_default_user_id()
        now_dt = datetime.now()
        day_str = (award_date or now_dt.date()).isoformat()
        ts = now_dt.isoformat(timespec="seconds")

        with self.db.connect() as con:
            cur = con.execute(
                """
                INSERT OR IGNORE INTO xp_transactions(user_id, amount, reason, idempotency_key, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (uid, int(amount), reason, idempotency_key, ts),
            )
            if cur.rowcount == 0:
                return 0

            row = con.execute("SELECT xp FROM users WHERE id = ?", (uid,)).fetchone()
            new_xp = (int(row["xp"]) if row else 0) + int(amount)
            lvl_prog = compute_level_progress(new_xp)

            con.execute(
                """
                UPDATE users
                SET xp = ?, level = ?, selected_title = ?
                WHERE id = ?
                """,
                (new_xp, lvl_prog.level, lvl_prog.title, uid),
            )
            con.execute(
                """
                INSERT INTO daily_statistics(date, user_id, xp_earned)
                VALUES (?, ?, ?)
                ON CONFLICT(date, user_id) DO UPDATE SET xp_earned = xp_earned + excluded.xp_earned
                """,
                (day_str, uid, int(amount)),
            )
        return int(amount)

    def _weekly_qualifying_break_count(self, uid: int, ref_date: date) -> int:
        iso_year, iso_week, _ = ref_date.isocalendar()
        week_start = datetime.fromisocalendar(iso_year, iso_week, 1).date()
        week_end = week_start + timedelta(days=6)
        with self.db.connect() as con:
            rows = con.execute(
                "SELECT ended_at FROM break_sessions WHERE user_id = ? AND qualifying = 1",
                (uid,),
            ).fetchall()
        count = 0
        for r in rows:
            d = datetime.fromisoformat(str(r["ended_at"])).date()
            if week_start <= d <= week_end:
                count += 1
        return count

    def process_break_completion(
        self,
        started_at: datetime,
        ended_at: datetime,
        actual_seconds: float,
        target_minutes: int = 30,
        trigger_type: str = "sleep",
        source_key: str | None = None,
        user_id: int | None = None,
    ) -> BreakRewardOutcome:
        """
        Persist break session and award XP/streaks/achievements only if actual_seconds >= 30 minutes.
        If source_key was already processed, returns 0 XP without duplicating breaks or rewards.
        """
        uid = user_id or self.db.get_default_user_id()
        before_profile = self.db.get_user_profile(uid)
        old_level = before_profile.level

        qualifying = actual_seconds >= QUALIFYING_REST_SECONDS
        break_id = self.db.record_break_session(
            started_at=started_at,
            ended_at=ended_at,
            target_minutes=target_minutes,
            actual_seconds=actual_seconds,
            qualifying=qualifying,
            trigger_type=trigger_type,
            source_key=source_key,
            user_id=uid,
        )

        if break_id is None:
            # Duplicate break submission blocked by source_key
            streak_now = self.streak_manager.get_streak_info(ended_at.date(), uid)
            return BreakRewardOutcome(
                qualifying=qualifying,
                break_id=None,
                xp_earned=0,
                old_level=old_level,
                new_level=old_level,
                new_title=before_profile.title,
                leveled_up=False,
                streak=streak_now,
            )

        if not qualifying:
            streak_now = self.streak_manager.get_streak_info(ended_at.date(), uid)
            return BreakRewardOutcome(
                qualifying=False,
                break_id=break_id,
                xp_earned=0,
                old_level=old_level,
                new_level=old_level,
                new_title=before_profile.title,
                leveled_up=False,
                streak=streak_now,
            )

        end_date = ended_at.date()
        streak_info = self.streak_manager.record_qualifying_break(end_date, uid)
        after_break_profile = self.db.get_user_profile(uid)
        total_breaks = after_break_profile.total_completed_breaks

        breakdown: list[tuple[str, int]] = []
        total_awarded = 0

        def _grant(amount: int, reason: str, key: str) -> None:
            nonlocal total_awarded
            got = self.award_xp_idempotent(amount, reason, key, award_date=end_date, user_id=uid)
            if got > 0:
                total_awarded += got
                breakdown.append((reason, got))

        # 1. Base qualifying break reward (100 XP for first 30m break, 50 XP for subsequent)
        if total_breaks == 1:
            _grant(100, "First 30-minute break completed", "first_30m_break")
        else:
            _grant(50, "30-minute break completed", f"qualifying_break:{break_id}")

        # 2. Break count milestones
        if total_breaks >= 3:
            _grant(150, "Completed 3 breaks milestone", "milestone_3_breaks")
        if total_breaks >= 5:
            _grant(250, "Completed 5 breaks milestone", "milestone_5_breaks")

        # 3. Streak milestones (anchored to streak start date so each distinct streak awards once)
        streak_anchor = (end_date - timedelta(days=max(0, streak_info.current_streak - 1))).isoformat()
        if streak_info.current_streak >= 3:
            _grant(200, "3-day rest streak achieved", f"streak_3_day:{streak_anchor}")
        if streak_info.current_streak >= 7:
            _grant(500, "7-day rest streak achieved", f"streak_7_day:{streak_anchor}")

        # 4. Weekly wellness goal (7 qualifying breaks in an ISO week)
        week_count = self._weekly_qualifying_break_count(uid, end_date)
        iso_year, iso_week, _ = end_date.isocalendar()
        if week_count >= 7:
            _grant(750, "Weekly wellness goal completed", f"weekly_goal:{iso_year}-W{iso_week:02d}")

        # 5. Achievements & their badge XP
        unlocked = self.achievement_manager.check_and_unlock(uid, ref_dt=ended_at)
        for ach in unlocked:
            if ach.xp_reward > 0:
                _grant(ach.xp_reward, f"Achievement: {ach.name}", f"achievement:{ach.code}")

        final_profile = self.db.get_user_profile(uid)
        lvl_prog = compute_level_progress(final_profile.xp)
        return BreakRewardOutcome(
            qualifying=True,
            break_id=break_id,
            xp_earned=total_awarded,
            xp_breakdown=breakdown,
            old_level=old_level,
            new_level=lvl_prog.level,
            new_title=lvl_prog.title,
            leveled_up=lvl_prog.level > old_level,
            unlocked_achievements=unlocked,
            streak=streak_info,
        )
