"""Isolated development/testing simulation for 4-hour usage + 30-minute break."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from core.activity_monitor import ActivityMonitor
from core.reward_engine import BreakRewardOutcome, RewardEngine
from core.sleep_manager import SleepManager
from database.db import DatabaseManager


@dataclass
class SimulationReport:
    simulated_usage_seconds: float
    simulated_rest_seconds: float
    warning_triggered: bool
    sleep_triggered: bool
    reward_outcome: BreakRewardOutcome
    final_xp: int
    final_level: int
    final_title: str
    awarded_to_production: bool


class SimulationRunner:
    """
    Simulates a full 4-hour active usage cycle + 30-minute rest in seconds.
    By default uses an isolated in-memory database so production XP is NEVER polluted.
    """

    def __init__(self, use_isolated_db: bool = True, production_db: DatabaseManager | None = None):
        self.use_isolated_db = use_isolated_db
        if use_isolated_db or production_db is None:
            self.db = DatabaseManager(":memory:")
            self.awarded_to_production = False
        else:
            self.db = production_db
            self.awarded_to_production = True

    def run_4h_usage_and_30m_break(
        self,
        limit_minutes: int = 240,
        warning_minutes: int = 5,
        rest_minutes: int = 30,
    ) -> SimulationReport:
        fake_mono = 1000.0
        fake_wall = datetime(2026, 12, 2, 9, 0, 0)
        sleep_called = False

        def mono() -> float:
            return fake_mono

        def now_wall() -> datetime:
            return fake_wall

        def today_fn():
            return fake_wall.date()

        def fake_sleep() -> None:
            nonlocal fake_mono, fake_wall, sleep_called
            sleep_called = True
            # Simulate full 30-minute Windows sleep duration
            fake_mono += rest_minutes * 60.0
            fake_wall += timedelta(minutes=rest_minutes)

        monitor = ActivityMonitor(
            inactivity_threshold=60,
            limit_minutes=limit_minutes,
            idle_provider=lambda: 0.5,
            monotonic_provider=mono,
            today_provider=today_fn,
        )
        sleep_mgr = SleepManager(sleep_fn=fake_sleep, monotonic_fn=mono, now_fn=now_wall)
        rewards = RewardEngine(self.db)

        warning_triggered = False
        # Step in 5s intervals (< 10s suspend-gap threshold) to accurately simulate 4 hours of active input
        step_seconds = 5.0
        total_steps = int((limit_minutes * 60) / step_seconds)

        for _ in range(total_steps):
            fake_mono += step_seconds
            fake_wall += timedelta(seconds=step_seconds)
            res = monitor.tick()
            self.db.record_active_delta(fake_wall.date().isoformat(), res.added_active_seconds)
            if sleep_mgr.should_warn(monitor.remaining_seconds(), warning_minutes, True):
                sleep_mgr.warning_shown = True
                warning_triggered = True

        # Trigger automatic sleep when limit reached
        eval_res = sleep_mgr.initiate_sleep("automatic_sleep_sim", rest_minutes=rest_minutes)
        assert eval_res is not None
        outcome = rewards.process_break_completion(
            started_at=eval_res.started_at,
            ended_at=eval_res.ended_at,
            actual_seconds=eval_res.slept_seconds,
            target_minutes=rest_minutes,
            trigger_type="simulation",
            source_key=f"sim:{eval_res.started_at.isoformat()}:{eval_res.ended_at.isoformat()}",
        )
        profile = self.db.get_user_profile()
        if self.use_isolated_db:
            self.db.close()

        return SimulationReport(
            simulated_usage_seconds=monitor.active_seconds,
            simulated_rest_seconds=eval_res.slept_seconds,
            warning_triggered=warning_triggered,
            sleep_triggered=sleep_called,
            reward_outcome=outcome,
            final_xp=profile.xp,
            final_level=profile.level,
            final_title=profile.title,
            awarded_to_production=self.awarded_to_production,
        )
