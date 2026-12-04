"""Configuration, theme tokens, paths, and logging setup for RestMode V2."""

from __future__ import annotations

import json
import logging
import os
import shutil
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any

APP_NAME = "RestMode"
APP_VERSION = "2.0.0"

# Default theme tokens (Espresso Copper / Gaming Wellness Launcher)
THEMES: dict[str, dict[str, str]] = {
    "espresso_copper": {
        "name": "Espresso Copper",
        "unlock_level": "1",
        "bg": "#281B14",
        "bg_secondary": "#1D130D",
        "card": "#19100B",
        "card_hover": "#322218",
        "border": "#3E2B1F",
        "primary": "#C48357",
        "primary_hover": "#D49569",
        "secondary": "#DFC7B4",
        "gold": "#E6B486",
        "danger": "#E06C5A",
        "warning": "#E0995A",
        "text": "#F5ECE4",
        "muted": "#9A8373",
    },
    "nothing_matrix": {
        "name": "Nothing Matrix",
        "unlock_level": "2",
        "bg": "#0B0C0E",
        "bg_secondary": "#101215",
        "card": "#14161A",
        "card_hover": "#1C1F25",
        "border": "#262930",
        "primary": "#FF3B1D",
        "primary_hover": "#FF563B",
        "secondary": "#38D9A9",
        "gold": "#FF6A3D",
        "danger": "#FF3B1D",
        "warning": "#FF7A33",
        "text": "#F2F3F5",
        "muted": "#7C828E",
    },
    "midnight_violet": {
        "name": "Midnight Violet",
        "unlock_level": "3",
        "bg": "#0D1117",
        "bg_secondary": "#161B26",
        "card": "#1D2533",
        "card_hover": "#232D3F",
        "border": "#2A3447",
        "primary": "#8B7CFF",
        "primary_hover": "#9D90FF",
        "secondary": "#38D9A9",
        "gold": "#FFC857",
        "danger": "#FF6B6B",
        "warning": "#FFB347",
        "text": "#F5F7FF",
        "muted": "#929CB0",
    },
    "emerald_pulse": {
        "name": "Emerald Pulse",
        "unlock_level": "3",
        "bg": "#0B1211",
        "bg_secondary": "#121C1A",
        "card": "#182623",
        "card_hover": "#1F302C",
        "border": "#273D38",
        "primary": "#38D9A9",
        "primary_hover": "#4EE6B8",
        "secondary": "#8B7CFF",
        "gold": "#FFC857",
        "danger": "#FF6B6B",
        "warning": "#FFB347",
        "text": "#F4FBF9",
        "muted": "#8DA6A0",
    },
    "cyber_amber": {
        "name": "Obsidian Amber",
        "unlock_level": "5",
        "bg": "#0F0E0D",
        "bg_secondary": "#181513",
        "card": "#211C19",
        "card_hover": "#2B2420",
        "border": "#362C27",
        "primary": "#FF8A3D",
        "primary_hover": "#FFA05C",
        "secondary": "#38D9A9",
        "gold": "#FFC857",
        "danger": "#FF6B6B",
        "warning": "#FFC857",
        "text": "#FAF6F2",
        "muted": "#A3958C",
    },
    "astral_gold": {
        "name": "Astral Gold",
        "unlock_level": "7",
        "bg": "#0C0F18",
        "bg_secondary": "#131826",
        "card": "#1A2135",
        "card_hover": "#222B44",
        "border": "#2C3756",
        "primary": "#FFC857",
        "primary_hover": "#FFD479",
        "secondary": "#38D9A9",
        "gold": "#8B7CFF",
        "danger": "#FF6B6B",
        "warning": "#FF9F43",
        "text": "#F7F8FC",
        "muted": "#95A0B8",
    },
}

DEFAULT_SETTINGS: dict[str, Any] = {
    "limit_minutes": 240,
    "warning_minutes": 5,
    "rest_minutes": 60,
    "snooze_minutes": 15,
    "inactivity_threshold_seconds": 60,
    "auto_sleep_enabled": True,
    "start_with_windows": False,
    "minimize_to_tray": True,
    "notifications_enabled": True,
    "sound_enabled": True,
    "dark_mode": True,
    "active_theme": "espresso_copper",
}


def get_app_dir() -> Path:
    """Return persistent user data directory under %APPDATA%\\RestMode (or override)."""
    override = os.environ.get("RESTMODE_DATA_DIR")
    if override:
        base = Path(override)
    else:
        appdata = os.getenv("APPDATA") or str(Path.home())
        base = Path(appdata) / APP_NAME
    base.mkdir(parents=True, exist_ok=True)
    return base


def get_settings_path() -> Path:
    return get_app_dir() / "settings.json"


def get_db_path() -> Path:
    return get_app_dir() / "restmode_v2.db"


def get_log_path() -> Path:
    return get_app_dir() / "restmode.log"


def resource_path(relative_path: str) -> Path:
    """Resolve bundled PyInstaller resource path or source tree path."""
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    return base / relative_path


def setup_logging() -> logging.Logger:
    logger = logging.getLogger("restmode")
    if logger.handlers:
        return logger
    logger.setLevel(logging.INFO)
    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
    try:
        fh = RotatingFileHandler(get_log_path(), maxBytes=1_000_000, backupCount=3, encoding="utf-8")
        fh.setFormatter(fmt)
        logger.addHandler(fh)
    except OSError:
        pass
    sh = logging.StreamHandler()
    sh.setFormatter(fmt)
    logger.addHandler(sh)
    return logger


def _clamp_int(value: Any, default: int, minimum: int, maximum: int) -> int:
    try:
        if isinstance(value, bool):
            return default
        return max(minimum, min(maximum, int(value)))
    except (TypeError, ValueError):
        return default


def recommended_rest_minutes(limit_minutes: int) -> int:
    """Return 1/4th of working limit minutes, clamped to 0–60 minutes (0–1 hour)."""
    return max(0, min(60, round(max(0, int(limit_minutes)) / 4)))


def sanitize_settings(raw: Any) -> dict[str, Any]:
    s = dict(DEFAULT_SETTINGS)
    if isinstance(raw, dict):
        s["limit_minutes"] = _clamp_int(raw.get("limit_minutes"), DEFAULT_SETTINGS["limit_minutes"], 1, 720)
        s["warning_minutes"] = _clamp_int(raw.get("warning_minutes"), DEFAULT_SETTINGS["warning_minutes"], 0, 60)
        s["rest_minutes"] = _clamp_int(raw.get("rest_minutes"), DEFAULT_SETTINGS["rest_minutes"], 0, 60)
        s["snooze_minutes"] = _clamp_int(raw.get("snooze_minutes"), DEFAULT_SETTINGS["snooze_minutes"], 1, 120)
        s["inactivity_threshold_seconds"] = _clamp_int(
            raw.get("inactivity_threshold_seconds"),
            DEFAULT_SETTINGS["inactivity_threshold_seconds"],
            10,
            600,
        )
        for bool_key in (
            "auto_sleep_enabled",
            "start_with_windows",
            "minimize_to_tray",
            "notifications_enabled",
            "sound_enabled",
            "dark_mode",
        ):
            if bool_key in raw:
                s[bool_key] = bool(raw[bool_key])
        theme = raw.get("active_theme")
        if isinstance(theme, str) and theme in THEMES:
            s["active_theme"] = theme
    return s


def load_settings() -> dict[str, Any]:
    path = get_settings_path()
    if not path.exists():
        settings = dict(DEFAULT_SETTINGS)
        save_settings(settings)
        return settings
    try:
        with path.open("r", encoding="utf-8") as f:
            raw = json.load(f)
        return sanitize_settings(raw)
    except Exception as exc:
        logger = logging.getLogger("restmode")
        logger.warning("Corrupted settings file (%s); backing up and restoring defaults.", exc)
        try:
            shutil.copy2(path, path.with_suffix(".corrupt.bak"))
        except OSError:
            pass
        settings = dict(DEFAULT_SETTINGS)
        save_settings(settings)
        return settings


def save_settings(settings: dict[str, Any]) -> dict[str, Any]:
    clean = sanitize_settings(settings)
    path = get_settings_path()
    tmp_path = path.with_suffix(".tmp")
    with tmp_path.open("w", encoding="utf-8") as f:
        json.dump(clean, f, indent=2)
    tmp_path.replace(path)
    return clean


def get_theme(theme_key: str | None = None) -> dict[str, str]:
    if theme_key and theme_key in THEMES:
        return THEMES[theme_key]
    return THEMES["espresso_copper"]
