"""Windows sleep management, wake detection, and 30-minute rest verification."""

from __future__ import annotations

import ctypes
import logging
import os
import time
from ctypes import wintypes
from dataclasses import dataclass
from datetime import datetime
from typing import Callable

logger = logging.getLogger("restmode.sleep")


class SYSTEM_POWER_STATUS(ctypes.Structure):
    _fields_ = [
        ("ACLineStatus", wintypes.BYTE),
        ("BatteryFlag", wintypes.BYTE),
        ("BatteryLifePercent", wintypes.BYTE),
        ("SystemStatusFlag", wintypes.BYTE),
        ("BatteryLifeTime", wintypes.DWORD),
        ("BatteryFullLifeTime", wintypes.DWORD),
    ]


if os.name == "nt":
    _powrprof = ctypes.WinDLL("powrprof", use_last_error=True)
    _powrprof.SetSuspendState.argtypes = [wintypes.BOOLEAN, wintypes.BOOLEAN, wintypes.BOOLEAN]
    _powrprof.SetSuspendState.restype = wintypes.BOOLEAN

    _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _kernel32.GetSystemPowerStatus.argtypes = [ctypes.POINTER(SYSTEM_POWER_STATUS)]
    _kernel32.GetSystemPowerStatus.restype = wintypes.BOOL


def get_battery_status() -> dict[str, object]:
    """Return battery percentage, AC status, and low-battery flag on Windows."""
    if os.name != "nt":
        return {"on_ac": True, "percent": 100, "low_battery": False}
    status = SYSTEM_POWER_STATUS()
    if not _kernel32.GetSystemPowerStatus(ctypes.byref(status)):
        return {"on_ac": True, "percent": 100, "low_battery": False}
    pct = int(status.BatteryLifePercent)
    on_ac = status.ACLineStatus == 1
    low = (not on_ac) and pct != 255 and pct <= 15
    return {"on_ac": on_ac, "percent": None if pct == 255 else pct, "low_battery": low}


def suspend_windows() -> None:
    """Request Windows Sleep via SetSuspendState without force-closing apps."""
    if os.name != "nt":
        raise RuntimeError("Windows Sleep API (SetSuspendState) is only available on Windows.")
    if not _powrprof.SetSuspendState(False, False, False):
        err = ctypes.get_last_error()
        msg = ctypes.FormatError(err).strip() if err else ""
        raise RuntimeError(
            msg or "Windows rejected the sleep request. Check power settings or system drivers."
        )


@dataclass
class RestEvaluation:
    slept_seconds: float
    qualifying: bool
    remaining_rest_seconds: float
    started_at: datetime
    ended_at: datetime
    trigger_type: str


class SleepManager:
    """
    Coordinates warnings, snooze state, Windows sleep invocation, and 30-minute rest tracking.
    """

    MINIMUM_QUALIFYING_REST_SECONDS = 30 * 60

    def __init__(
        self,
        sleep_fn: Callable[[], None] | None = None,
        monotonic_fn: Callable[[], float] | None = None,
        now_fn: Callable[[], datetime] | None = None,
    ):
        self._sleep_fn = sleep_fn or suspend_windows
        self._monotonic = monotonic_fn or time.monotonic
        self._now = now_fn or datetime.now

        self.is_sleeping: bool = False
        self.warning_shown: bool = False
        self.snoozed_until: float = 0.0
        self.sleep_cancelled_for_cycle: bool = False

        # Active rest-tracking state (when sleeping or continuing rest after early wake)
        self.rest_active: bool = False
        self.rest_started_wall: datetime | None = None
        self.rest_started_mono: float = 0.0
        self.rest_target_minutes: int = 30
        self.rest_trigger_type: str = "automatic"
        self.early_wake_notified: bool = False
        self._awaiting_async_wake: bool = False

    def is_snoozed(self) -> bool:
        return self._monotonic() < self.snoozed_until

    def snooze_remaining_seconds(self) -> int:
        return max(0, int(self.snoozed_until - self._monotonic()))

    def snooze(self, minutes: int) -> None:
        mins = max(1, int(minutes))
        self.snoozed_until = self._monotonic() + mins * 60.0
        self.warning_shown = False

    def cancel_upcoming_sleep(self) -> None:
        self.sleep_cancelled_for_cycle = True
        self.warning_shown = False

    def reset_cycle_flags(self) -> None:
        self.warning_shown = False
        self.snoozed_until = 0.0
        self.sleep_cancelled_for_cycle = False

    def should_warn(self, remaining_seconds: float, warning_minutes: int, auto_sleep_enabled: bool) -> bool:
        if not auto_sleep_enabled or self.sleep_cancelled_for_cycle or self.warning_shown or self.is_snoozed():
            return False
        warn_secs = max(0, int(warning_minutes)) * 60.0
        return warn_secs > 0 and 0.0 < remaining_seconds <= warn_secs

    def should_auto_sleep(self, remaining_seconds: float, auto_sleep_enabled: bool) -> bool:
        if not auto_sleep_enabled or self.sleep_cancelled_for_cycle or self.is_snoozed():
            return False
        return remaining_seconds <= 0.0

    def initiate_sleep(self, trigger_type: str, rest_minutes: int) -> RestEvaluation | None:
        """
        Invoke Windows Sleep. If SetSuspendState blocks until resume, immediately returns a
        RestEvaluation. If it returns asynchronously (Modern Standby), arms async wake detection
        and returns None until check_wake() detects resume or rest completion.
        """
        if self.is_sleeping:
            return None
        self.is_sleeping = True
        self.rest_target_minutes = max(0, min(60, int(rest_minutes)))
        self.rest_trigger_type = trigger_type
        before_mono = self._monotonic()
        before_wall = self._now()
        try:
            self._sleep_fn()
        finally:
            self.is_sleeping = False

        after_mono = self._monotonic()
        after_wall = self._now()

        # On S3 sleep, monotonic may pause while wall clock advances; guard against negative clock shifts
        wall_elapsed = max(0.0, (after_wall - before_wall).total_seconds())
        mono_elapsed = max(0.0, after_mono - before_mono)
        slept_elapsed = max(wall_elapsed, mono_elapsed)

        if self.rest_target_minutes <= 0:
            self.clear_rest()
            if slept_elapsed >= 5.0:
                return self._evaluate_rest(slept_elapsed, before_wall, after_wall)
            return None

        self.rest_started_wall = before_wall
        self.rest_started_mono = before_mono
        self.rest_active = True
        self.early_wake_notified = False

        if slept_elapsed >= 5.0:
            # Synchronous suspend completed upon wake
            self._awaiting_async_wake = False
            return self._evaluate_rest(slept_elapsed, before_wall, after_wall)

        # Asynchronous return (Modern Standby S0ix or fast suspend)
        self._awaiting_async_wake = True
        return None

    def start_manual_rest(self, rest_minutes: int = 30) -> None:
        """Start an in-app rest countdown without calling Windows sleep."""
        self.rest_active = True
        self.rest_started_wall = self._now()
        self.rest_started_mono = self._monotonic()
        self.rest_target_minutes = max(1, int(rest_minutes))
        self.rest_trigger_type = "manual_rest"
        self.early_wake_notified = False
        self._awaiting_async_wake = False

    def current_rest_elapsed_seconds(self) -> float:
        if not self.rest_active or self.rest_started_wall is None:
            return 0.0
        wall_elapsed = max(0.0, (self._now() - self.rest_started_wall).total_seconds())
        mono_elapsed = max(0.0, self._monotonic() - self.rest_started_mono)
        return max(wall_elapsed, mono_elapsed)

    def current_rest_remaining_seconds(self) -> float:
        if not self.rest_active:
            return 0.0
        target = self.rest_target_minutes * 60.0
        return max(0.0, target - self.current_rest_elapsed_seconds())

    def check_wake_or_rest_completion(self, dt: float, idle_secs: float) -> RestEvaluation | None:
        """
        Monitor ongoing rest session. Returns RestEvaluation when:
        - Target rest duration completes (>= rest_target_minutes * 60), OR
        - Early wake is detected on an async sleep (notifies once, keeps rest active if user continues).
        """
        if not self.rest_active or self.rest_started_wall is None:
            return None

        elapsed = self.current_rest_elapsed_seconds()
        target_secs = self.rest_target_minutes * 60.0

        if elapsed >= target_secs:
            ended_wall = self._now()
            start_wall = self.rest_started_wall
            trig = self.rest_trigger_type
            self.clear_rest()
            return self._evaluate_rest(elapsed, start_wall, ended_wall, trigger_type=trig)

        # Detect async Modern Standby wake: large tick gap or user input >= 15s after suspend
        if self._awaiting_async_wake and not self.early_wake_notified:
            if dt >= 10.0 or (elapsed >= 15.0 and idle_secs < 60.0):
                self._awaiting_async_wake = False
                self.early_wake_notified = True
                return self._evaluate_rest(elapsed, self.rest_started_wall, self._now())

        return None

    def finish_rest_now(self) -> RestEvaluation | None:
        if not self.rest_active or self.rest_started_wall is None:
            return None
        elapsed = self.current_rest_elapsed_seconds()
        start_wall = self.rest_started_wall
        ended_wall = self._now()
        trig = self.rest_trigger_type
        self.clear_rest()
        return self._evaluate_rest(elapsed, start_wall, ended_wall, trigger_type=trig)

    def clear_rest(self) -> None:
        self.rest_active = False
        self.rest_started_wall = None
        self.rest_started_mono = 0.0
        self.early_wake_notified = False
        self._awaiting_async_wake = False

    def _evaluate_rest(
        self,
        slept_seconds: float,
        started_at: datetime,
        ended_at: datetime,
        trigger_type: str | None = None,
    ) -> RestEvaluation:
        # Qualifying break XP requires >= 30 minutes actual rest per specification
        qualifying = slept_seconds >= self.MINIMUM_QUALIFYING_REST_SECONDS
        if self.rest_target_minutes <= 0:
            remaining = 0.0
        else:
            target_secs = self.rest_target_minutes * 60
            remaining = max(0.0, target_secs - slept_seconds)
        return RestEvaluation(
            slept_seconds=slept_seconds,
            qualifying=qualifying,
            remaining_rest_seconds=remaining,
            started_at=started_at,
            ended_at=ended_at,
            trigger_type=trigger_type or self.rest_trigger_type,
        )
