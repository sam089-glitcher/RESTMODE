"""Unit tests for activity timer, idle filtering, suspend gaps, sleep/rest verification, and settings recovery."""

from __future__ import annotations

from datetime import date, datetime, timedelta

from config.settings import DEFAULT_SETTINGS, load_settings, recommended_rest_minutes, sanitize_settings
from core.activity_monitor import ActivityMonitor
from core.sleep_manager import SleepManager


def test_activity_timer_counts_active_and_ignores_idle():
    mono = 100.0
    idle = 2.0
    today = date(2026, 12, 2)

    mon = ActivityMonitor(
        inactivity_threshold=60,
        limit_minutes=240,
        idle_provider=lambda: idle,
        monotonic_provider=lambda: mono,
        today_provider=lambda: today,
    )

    # 5 active 1s ticks
    for _ in range(5):
        mono += 1.0
        res = mon.tick()
        assert res.is_active is True
    assert mon.active_seconds == 5.0

    # User becomes idle (>= 60s) -> must NOT accumulate active time
    idle = 65.0
    for _ in range(5):
        mono += 1.0
        res = mon.tick()
        assert res.is_active is False
        assert res.added_active_seconds == 0.0
    assert mon.active_seconds == 5.0


def test_pause_resume_suspend_gap_and_midnight_rollover():
    mono = 10.0
    today = date(2026, 12, 2)
    mon = ActivityMonitor(
        inactivity_threshold=60,
        limit_minutes=240,
        idle_provider=lambda: 1.0,
        monotonic_provider=lambda: mono,
        today_provider=lambda: today,
    )

    mon.pause()
    mono += 5.0
    assert mon.tick().added_active_seconds == 0.0

    mon.resume()
    mono += 3.0
    assert mon.tick().added_active_seconds == 3.0

    # Large suspend gap (dt=600s >= 10s) must clamp to 1.0s instead of adding 600s
    mono += 600.0
    gap_res = mon.tick()
    assert gap_res.suspend_gap_detected is True
    assert gap_res.added_active_seconds == 1.0
    assert mon.active_seconds == 4.0

    # Midnight rollover resets active_seconds
    today = date(2026, 12, 3)
    mono += 1.0
    roll_res = mon.tick()
    assert roll_res.day_rolled_over is True
    assert mon.active_seconds == 1.0


def test_sleep_manager_warning_snooze_and_rest_validation():
    mono = 500.0
    wall = datetime(2026, 12, 2, 13, 0, 0)

    def advance(secs: float):
        nonlocal mono, wall
        mono += secs
        wall += timedelta(seconds=secs)

    def sync_sleep_30m():
        advance(30 * 60.0)

    sm = SleepManager(sleep_fn=sync_sleep_30m, monotonic_fn=lambda: mono, now_fn=lambda: wall)
    assert sm.should_warn(remaining_seconds=240, warning_minutes=5, auto_sleep_enabled=True) is True

    sm.snooze(15)
    assert sm.is_snoozed() is True
    assert sm.should_auto_sleep(remaining_seconds=0, auto_sleep_enabled=True) is False

    advance(15 * 60.0 + 1.0)
    assert sm.should_auto_sleep(remaining_seconds=0, auto_sleep_enabled=True) is True

    eval_res = sm.initiate_sleep("automatic_sleep", rest_minutes=30)
    assert eval_res is not None
    assert eval_res.qualifying is True
    assert eval_res.slept_seconds == 1800.0


def test_sleep_manager_early_wake_detection():
    mono = 100.0
    wall = datetime(2026, 12, 2, 15, 0, 0)

    def async_sleep():
        # Modern Standby returns immediately without blocking
        pass

    sm = SleepManager(sleep_fn=async_sleep, monotonic_fn=lambda: mono, now_fn=lambda: wall)
    res = sm.initiate_sleep("automatic_sleep", rest_minutes=30)
    assert res is None

    # User wakes laptop after 10 minutes
    mono += 600.0
    wall += timedelta(minutes=10)
    wake_eval = sm.check_wake_or_rest_completion(dt=600.0, idle_secs=1.0)
    assert wake_eval is not None
    assert wake_eval.qualifying is False
    assert int(wake_eval.remaining_rest_seconds) == 20 * 60


def test_corrupted_settings_file_recovers_to_defaults(tmp_path, monkeypatch):
    monkeypatch.setenv("RESTMODE_DATA_DIR", str(tmp_path))
    settings_file = tmp_path / "settings.json"
    settings_file.write_text("{corrupt json!!!", encoding="utf-8")

    loaded = load_settings()
    assert loaded["limit_minutes"] == DEFAULT_SETTINGS["limit_minutes"]
    assert loaded["rest_minutes"] == 60
    assert (tmp_path / "settings.corrupt.bak").exists()


def test_rest_minutes_clamped_between_0_and_60():
    assert sanitize_settings({"rest_minutes": -10})["rest_minutes"] == 0
    assert sanitize_settings({"rest_minutes": 0})["rest_minutes"] == 0
    assert sanitize_settings({"rest_minutes": 45})["rest_minutes"] == 45
    assert sanitize_settings({"rest_minutes": 180})["rest_minutes"] == 60


def test_recommended_rest_is_one_fourth_capped_at_60():
    assert recommended_rest_minutes(60) == 15
    assert recommended_rest_minutes(120) == 30
    assert recommended_rest_minutes(180) == 45
    assert recommended_rest_minutes(240) == 60
    assert recommended_rest_minutes(480) == 60


def test_sleep_manager_zero_rest_minutes_skips_rest_countdown():
    sm = SleepManager(sleep_fn=lambda: None)
    res = sm.initiate_sleep("manual_sleep", rest_minutes=0)
    assert res is None
    assert sm.rest_active is False
    assert sm.current_rest_remaining_seconds() == 0.0

