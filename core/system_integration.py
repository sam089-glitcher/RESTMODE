"""Windows startup registration, single-instance guard, and optional sound cues."""

from __future__ import annotations

import ctypes
import logging
import os
import sys
from pathlib import Path

from config.settings import APP_NAME

logger = logging.getLogger("restmode.sys")


def set_windows_startup(enabled: bool, entrypoint_path: str | Path | None = None) -> None:
    """Register or remove RestMode V2 in HKCU Run registry key."""
    if os.name != "nt":
        return
    try:
        import winreg

        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Run",
            0,
            winreg.KEY_SET_VALUE,
        ) as key:
            if enabled:
                exe = sys.executable
                if getattr(sys, "frozen", False):
                    command = f'"{exe}"'
                else:
                    if os.path.basename(exe).lower() == "python.exe":
                        pythonw = os.path.join(os.path.dirname(exe), "pythonw.exe")
                        if os.path.exists(pythonw):
                            exe = pythonw
                    script = os.path.abspath(str(entrypoint_path or os.path.join(os.path.dirname(__file__), "..", "main.py")))
                    command = f'"{exe}" "{script}"'
                winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, command)
            else:
                try:
                    winreg.DeleteValue(key, APP_NAME)
                except FileNotFoundError:
                    pass
    except Exception as exc:
        logger.error("Failed to update Windows startup setting: %s", exc)
        raise RuntimeError(f"Could not update Windows startup setting: {exc}") from exc


class SingleInstanceMutex:
    """Named Win32 Mutex to prevent multiple concurrent RestMode instances."""

    def __init__(self, name: str = "Local\\RestModeV2_SingleInstanceMutex"):
        self.name = name
        self._handle = None
        self.already_running = False

    def acquire(self) -> bool:
        if os.name != "nt":
            return True
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        handle = kernel32.CreateMutexW(None, False, self.name)
        err = ctypes.get_last_error()
        self._handle = handle
        # ERROR_ALREADY_EXISTS = 183
        if err == 183:
            self.already_running = True
            return False
        return True

    def release(self) -> None:
        if os.name == "nt" and self._handle:
            ctypes.WinDLL("kernel32").CloseHandle(self._handle)
            self._handle = None


def play_chime(kind: str = "info", enabled: bool = True) -> None:
    """Play a subtle non-blocking Windows chime if sound preferences are enabled."""
    if not enabled or os.name != "nt":
        return
    try:
        import winsound

        flag = winsound.MB_ICONASTERISK if kind == "info" else winsound.MB_ICONEXCLAMATION
        winsound.MessageBeep(flag)
    except Exception:
        pass
