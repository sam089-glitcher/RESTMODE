"""Unit tests for rest streak calculation, restart persistence, and gap resets."""

from __future__ import annotations

from datetime import date, datetime, timedelta

from core.reward_engine import RewardEngine
from core.streak_manager import StreakManager
from database.db import DatabaseManager


def test_streak_increments_across_consecutive_days(tmp_path):
    db_file = tmp_path / "streaks.db"
    db = DatabaseManager(db_file)
    sm = StreakManager(db)

    d1 = date(2026, 12, 1)
    s1 = sm.record_qualifying_break(d1)
    assert s1.current_streak == 1
    assert s1.longest_streak == 1

    # Second break on the same day must NOT inflate streak
    s1_dup = sm.record_qualifying_break(d1)
    assert s1_dup.current_streak == 1

    # Consecutive days
    s2 = sm.record_qualifying_break(d1 + timedelta(days=1))
    s3 = sm.record_qualifying_break(d1 + timedelta(days=2))
    assert s2.current_streak == 2
    assert s3.current_streak == 3
    assert s3.longest_streak == 3
    db.close()

    # Re-open DB simulating app restart -> streak persists!
    db_reopened = DatabaseManager(db_file)
    sm2 = StreakManager(db_reopened)
    info = sm2.get_streak_info(today=d1 + timedelta(days=3))
    assert info.current_streak == 3
    assert info.longest_streak == 3
    db_reopened.close()


def test_streak_resets_after_missed_day_while_preserving_longest():
    db = DatabaseManager(":memory:")
    sm = StreakManager(db)

    d1 = date(2026, 12, 1)
    sm.record_qualifying_break(d1)
    sm.record_qualifying_break(d1 + timedelta(days=1))
    sm.record_qualifying_break(d1 + timedelta(days=2))

    # Effective streak drops to 0 if 2+ days pass without a break
    stale = sm.get_streak_info(today=d1 + timedelta(days=4))
    assert stale.current_streak == 0
    assert stale.longest_streak == 3

    # Next qualifying break restarts current streak at 1, keeps longest=3
    restarted = sm.record_qualifying_break(d1 + timedelta(days=5))
    assert restarted.current_streak == 1
    assert restarted.longest_streak == 3
    db.close()


def test_short_break_does_not_advance_streak():
    db = DatabaseManager(":memory:")
    engine = RewardEngine(db)
    end = datetime(2026, 12, 2, 15, 0, 0)
    engine.process_break_completion(
        started_at=end - timedelta(minutes=15),
        ended_at=end,
        actual_seconds=900,
        target_minutes=30,
        source_key="short_streak",
    )
    info = engine.streak_manager.get_streak_info(today=end.date())
    assert info.current_streak == 0
    db.close()
