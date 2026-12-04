"""Unit tests for XP calculation, level progression, achievements, duplicate prevention, and simulation."""

from __future__ import annotations

from datetime import datetime, timedelta

from core.reward_engine import RewardEngine, compute_level_progress
from core.simulation import SimulationRunner
from database.db import DatabaseManager


def _do_break(engine: RewardEngine, end_dt: datetime, duration_mins: int = 30, key: str | None = None):
    start_dt = end_dt - timedelta(minutes=duration_mins)
    return engine.process_break_completion(
        started_at=start_dt,
        ended_at=end_dt,
        actual_seconds=duration_mins * 60.0,
        target_minutes=30,
        trigger_type="sleep",
        source_key=key or f"brk:{end_dt.isoformat()}",
    )


def test_level_progression_thresholds():
    assert (compute_level_progress(0).level, compute_level_progress(0).title) == (1, "Beginner")
    assert (compute_level_progress(200).level, compute_level_progress(200).title) == (2, "Explorer")
    assert (compute_level_progress(500).level, compute_level_progress(500).title) == (3, "Consistent")
    assert (compute_level_progress(1000).level, compute_level_progress(1000).title) == (4, "Focus Master")
    assert (compute_level_progress(1800).level, compute_level_progress(1800).title) == (5, "Discipline Pro")
    assert (compute_level_progress(2800).level, compute_level_progress(2800).title) == (6, "Wellness Champion")
    assert (compute_level_progress(4200).level, compute_level_progress(4200).title) == (7, "Elite Restorer")
    max_lvl = compute_level_progress(6500)
    assert (max_lvl.level, max_lvl.title) == (8, "Legend")
    assert max_lvl.next_level_xp is None
    assert max_lvl.progress_ratio == 1.0


def test_short_break_does_not_award_xp():
    db = DatabaseManager(":memory:")
    engine = RewardEngine(db)
    end = datetime(2026, 12, 2, 14, 0, 0)
    outcome = _do_break(engine, end, duration_mins=29, key="short_1")
    assert outcome.qualifying is False
    assert outcome.xp_earned == 0
    profile = db.get_user_profile()
    assert profile.xp == 0
    assert profile.total_completed_breaks == 0
    db.close()


def test_first_break_and_duplicate_xp_prevention():
    db = DatabaseManager(":memory:")
    engine = RewardEngine(db)
    end = datetime(2026, 12, 2, 10, 30, 0)  # Also before noon -> Early Bird!

    first = _do_break(engine, end, duration_mins=30, key="same_break_key")
    assert first.qualifying is True
    # 100 (first 30m break) + 50 (First Rest badge) + 75 (Early Bird badge) = 225 XP -> Level 2!
    assert first.xp_earned == 225
    assert first.leveled_up is True
    assert first.new_level == 2

    # Replay exact same source_key -> 0 XP
    dup = _do_break(engine, end, duration_mins=30, key="same_break_key")
    assert dup.xp_earned == 0

    # Replay direct idempotent XP key -> 0 XP
    assert engine.award_xp_idempotent(100, "Duplicate", "first_30m_break") == 0
    assert db.get_user_profile().xp == 225
    db.close()


def test_milestones_weekly_goal_and_achievements():
    db = DatabaseManager(":memory:")
    engine = RewardEngine(db)
    # Monday morning start of an ISO week
    base = datetime(2026, 11, 30, 10, 0, 0)

    # Complete 7 qualifying breaks across 7 consecutive days (last one at 21:00 -> Night Owl)
    outcomes = []
    for day in range(7):
        hour = 21 if day == 6 else 14
        dt = (base + timedelta(days=day)).replace(hour=hour)
        outcomes.append(_do_break(engine, dt, duration_mins=30, key=f"wk_{day}"))

    # Break #3 grants 150 milestone bonus
    assert any(reason == "Completed 3 breaks milestone" and amt == 150 for reason, amt in outcomes[2].xp_breakdown)
    # Day 3 grants 3-day streak 200 XP + Consistency King badge
    assert any(reason == "3-day rest streak achieved" and amt == 200 for reason, amt in outcomes[2].xp_breakdown)
    # Break #5 grants 250 milestone bonus
    assert any(reason == "Completed 5 breaks milestone" and amt == 250 for reason, amt in outcomes[4].xp_breakdown)
    # Day 7 grants 7-day streak 500 XP + Weekly wellness goal 750 XP
    assert any(reason == "7-day rest streak achieved" and amt == 500 for reason, amt in outcomes[6].xp_breakdown)
    assert any(reason == "Weekly wellness goal completed" and amt == 750 for reason, amt in outcomes[6].xp_breakdown)

    unlocked_codes = {a.code for a in engine.achievement_manager.get_all_statuses() if a.unlocked}
    assert {"first_rest", "consistency_king", "night_owl", "weekly_champion"}.issubset(unlocked_codes)
    assert "early_bird" not in unlocked_codes  # all were at 14:00 or 21:00
    db.close()


def test_discipline_elite_and_rest_master_achievements():
    db = DatabaseManager(":memory:")
    engine = RewardEngine(db)
    base = datetime(2026, 1, 1, 13, 0, 0)
    for i in range(100):
        dt = base + timedelta(hours=i * 2)
        _do_break(engine, dt, duration_mins=30, key=f"mass_{i}")

    unlocked = {a.code for a in engine.achievement_manager.get_all_statuses() if a.unlocked}
    assert {"discipline", "elite_rest", "rest_master"}.issubset(unlocked)
    assert db.get_user_profile().total_completed_breaks == 100
    db.close()


def test_simulation_is_isolated_from_production_db(tmp_path, monkeypatch):
    monkeypatch.setenv("RESTMODE_DATA_DIR", str(tmp_path))
    prod_db = DatabaseManager()
    assert prod_db.get_user_profile().xp == 0

    runner = SimulationRunner(use_isolated_db=True, production_db=prod_db)
    report = runner.run_4h_usage_and_30m_break()
    assert report.simulated_usage_seconds == 240 * 60
    assert report.simulated_rest_seconds == 30 * 60
    assert report.warning_triggered is True
    assert report.sleep_triggered is True
    assert report.reward_outcome.xp_earned > 0
    assert report.awarded_to_production is False

    # Production DB must remain untouched
    assert prod_db.get_user_profile().xp == 0
    prod_db.close()
