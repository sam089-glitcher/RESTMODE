"""Windows input activity monitoring using GetLastInputInfo (no keystroke hooks)."""

from __future__ import annotations

import ctypes
import logging
import os
import time
from ctypes import wintypes
from dataclasses import dataclass
from datetime import date, datetime
from typing import Callable

logger = logging.getLogger("restmode.activity")


class LASTINPUTINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]


if os.name == "nt":
    _user32 = ctypes.WinDLL("user32", use_last_error=True)
    _user32.GetLastInputInfo.argtypes = [ctypes.POINTER(LASTINPUTINFO)]
    _user32.GetLastInputInfo.restype = wintypes.BOOL

    _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _kernel32.GetTickCount.argtypes = []
    _kernel32.GetTickCount.restype = wintypes.DWORD


def get_windows_idle_seconds() -> float:
    """Return seconds elapsed since the last Windows mouse/keyboard input event."""
    if os.name != "nt":
        return 0.0
    info = LASTINPUTINFO()
    info.cbSize = ctypes.sizeof(info)
    if not _user32.GetLastInputInfo(ctypes.byref(info)):
        return 0.0
    tick = _kernel32.GetTickCount()
    elapsed_ms = (tick - info.dwTime) & 0xFFFFFFFF
    return elapsed_ms / 1000.0


@dataclass
class TickResult:
    dt: float
    idle_seconds: float
    is_active: bool
    added_active_seconds: float
    day_rolled_over: bool
    suspend_gap_detected: bool


class ActivityMonitor:
    """Tracks active usage using monotonic elapsed time and Win32 last-input timestamps."""

    def __init__(
        self,
        inactivity_threshold: int = 60,
        limit_minutes: int = 240,
        idle_provider: Callable[[], float] | None = None,
        monotonic_provider: Callable[[], float] | None = None,
        today_provider: Callable[[], date] | None = None,
    ):
        self.inactivity_threshold = max(10, int(inactivity_threshold))
        self.limit_minutes = max(1, int(limit_minutes))
        self._idle_provider = idle_provider or get_windows_idle_seconds
        self._monotonic = monotonic_provider or time.monotonic
        self._today_provider = today_provider or (lambda: datetime.now().date())

        self.monitoring: bool = True
        self.paused: bool = False
        self.active_seconds: float = 0.0
        self.daily_active_seconds: float = 0.0
        self.current_date: date = self._today_provider()
        self.last_tick: float = self._monotonic()
        self.last_idle_seconds: float = 0.0
        self.currently_active: bool = True

    def configure(self, inactivity_threshold: int, limit_minutes: int) -> None:
        self.inactivity_threshold = max(10, int(inactivity_threshold))
        self.limit_minutes = max(1, int(limit_minutes))

    def start(self) -> None:
        self.monitoring = True
        self.paused = False
        self.last_tick = self._monotonic()

    def pause(self) -> None:
        self.paused = True

    def resume(self) -> None:
        self.paused = False
        self.monitoring = True
        self.last_tick = self._monotonic()

    def reset_session(self) -> None:
        self.active_seconds = 0.0
        self.last_tick = self._monotonic()

    def reset_daily(self) -> None:
        self.active_seconds = 0.0
        self.daily_active_seconds = 0.0
        self.last_tick = self._monotonic()

    def remaining_seconds(self) -> float:
        return max(0.0, self.limit_minutes * 60.0 - self.active_seconds)

    def progress_ratio(self) -> float:
        limit = max(1.0, self.limit_minutes * 60.0)
        return min(1.0, self.active_seconds / limit)

    def tick(self) -> TickResult:
        now = self._monotonic()
        raw_dt = now - self.last_tick
        # Guard against negative monotonic glitches
        dt = max(0.0, raw_dt)
        self.last_tick = now

        today = self._today_provider()
        rolled = False
        if today != self.current_date:
            self.current_date = today
            self.active_seconds = 0.0
            self.daily_active_seconds = 0.0
            rolled = True

        idle = max(0.0, float(self._idle_provider()))
        self.last_idle_seconds = idle
        suspend_gap = dt >= 10.0

        if not self.monitoring or self.paused:
            self.currently_active = False
            return TickResult(
                dt=dt,
                idle_seconds=idle,
                is_active=False,
                added_active_seconds=0.0,
                day_rolled_over=rolled,
                suspend_gap_detected=suspend_gap,
            )

        is_active = idle < self.inactivity_threshold
        self.currently_active = is_active
        added = 0.0
        if is_active:
            # Exclude system suspend intervals from active screen-time accumulation
            added = 1.0 if suspend_gap else dt
            self.active_seconds += added
            self.daily_active_seconds += added

        return TickResult(
            dt=dt,
            idle_seconds=idle,
            is_active=is_active,
            added_active_seconds=added,
            day_rolled_over=rolled,
            suspend_gap_detected=suspend_gap,
        )
