"""SQLite database abstraction layer for RestMode V2."""

from __future__ import annotations

import contextlib
import logging
import os
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any, Iterator

from config.settings import get_db_path
from database.models import ACHIEVEMENT_DEFINITIONS, UserProfile

logger = logging.getLogger("restmode.db")


class DatabaseManager:
    """Thread-safe SQLite database manager with transactional integrity and idempotent XP writes."""

    def __init__(self, db_path: Path | str | None = None):
        if db_path == ":memory:":
            self.db_path = ":memory:"
            self._shared_mem_con: sqlite3.Connection | None = sqlite3.connect(":memory:", check_same_thread=False)
            self._shared_mem_con.row_factory = sqlite3.Row
            self._shared_mem_con.execute("PRAGMA foreign_keys = ON")
        else:
            path = Path(db_path) if db_path is not None else get_db_path()
            path.parent.mkdir(parents=True, exist_ok=True)
            self.db_path = str(path)
            self._shared_mem_con = None
        self.init_schema()

    @contextlib.contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        if self._shared_mem_con is not None:
            con = self._shared_mem_con
            try:
                yield con
                con.commit()
            except Exception:
                con.rollback()
                raise
            return

        con = sqlite3.connect(self.db_path, timeout=15.0, check_same_thread=False)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA foreign_keys = ON")
        try:
            yield con
            con.commit()
        except Exception:
            con.rollback()
            raise
        finally:
            con.close()

    def init_schema(self) -> None:
        with self.connect() as con:
            if self.db_path != ":memory:":
                con.execute("PRAGMA journal_mode = WAL")
            con.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT UNIQUE NOT NULL,
                    xp INTEGER NOT NULL DEFAULT 0,
                    level INTEGER NOT NULL DEFAULT 1,
                    current_streak INTEGER NOT NULL DEFAULT 0,
                    longest_streak INTEGER NOT NULL DEFAULT 0,
                    last_break_date TEXT,
                    total_active_seconds REAL NOT NULL DEFAULT 0.0,
                    total_rest_seconds REAL NOT NULL DEFAULT 0.0,
                    total_completed_breaks INTEGER NOT NULL DEFAULT 0,
                    selected_theme TEXT NOT NULL DEFAULT 'midnight_violet',
                    selected_title TEXT NOT NULL DEFAULT 'Beginner',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS usage_sessions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    started_at TEXT NOT NULL,
                    ended_at TEXT,
                    active_seconds REAL NOT NULL DEFAULT 0.0,
                    limit_minutes INTEGER NOT NULL DEFAULT 240,
                    completed INTEGER NOT NULL DEFAULT 0
                );

                CREATE TABLE IF NOT EXISTS break_sessions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    started_at TEXT NOT NULL,
                    ended_at TEXT NOT NULL,
                    target_minutes INTEGER NOT NULL DEFAULT 30,
                    actual_seconds REAL NOT NULL DEFAULT 0.0,
                    qualifying INTEGER NOT NULL DEFAULT 0,
                    trigger_type TEXT NOT NULL DEFAULT 'sleep',
                    source_key TEXT UNIQUE
                );

                CREATE TABLE IF NOT EXISTS sleep_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    event_type TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    details TEXT NOT NULL DEFAULT '',
                    duration_seconds REAL NOT NULL DEFAULT 0.0
                );

                CREATE TABLE IF NOT EXISTS xp_transactions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    amount INTEGER NOT NULL,
                    reason TEXT NOT NULL,
                    idempotency_key TEXT UNIQUE NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS achievements (
                    code TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    description TEXT NOT NULL,
                    condition_text TEXT NOT NULL,
                    xp_reward INTEGER NOT NULL DEFAULT 0,
                    icon_name TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS user_achievements (
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    achievement_code TEXT NOT NULL REFERENCES achievements(code) ON DELETE CASCADE,
                    unlocked_at TEXT NOT NULL,
                    PRIMARY KEY (user_id, achievement_code)
                );

                CREATE TABLE IF NOT EXISTS daily_statistics (
                    date TEXT NOT NULL,
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    active_seconds REAL NOT NULL DEFAULT 0.0,
                    rest_seconds REAL NOT NULL DEFAULT 0.0,
                    completed_breaks INTEGER NOT NULL DEFAULT 0,
                    xp_earned INTEGER NOT NULL DEFAULT 0,
                    PRIMARY KEY (date, user_id)
                );
                """
            )
            self._seed_defaults(con)

    def _seed_defaults(self, con: sqlite3.Connection) -> None:
        username = os.environ.get("USERNAME") or "RestModeUser"
        now = datetime.now().isoformat(timespec="seconds")
        con.execute(
            """
            INSERT OR IGNORE INTO users(username, created_at)
            VALUES (?, ?)
            """,
            (username, now),
        )
        for item in ACHIEVEMENT_DEFINITIONS:
            con.execute(
                """
                INSERT INTO achievements(code, name, description, condition_text, xp_reward, icon_name)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(code) DO UPDATE SET
                    name = excluded.name,
                    description = excluded.description,
                    condition_text = excluded.condition_text,
                    xp_reward = excluded.xp_reward,
                    icon_name = excluded.icon_name
                """,
                (
                    item["code"],
                    item["name"],
                    item["description"],
                    item["condition_text"],
                    item["xp_reward"],
                    item["icon_name"],
                ),
            )

    def get_default_user_id(self) -> int:
        with self.connect() as con:
            row = con.execute("SELECT id FROM users ORDER BY id ASC LIMIT 1").fetchone()
            if row is None:
                self._seed_defaults(con)
                row = con.execute("SELECT id FROM users ORDER BY id ASC LIMIT 1").fetchone()
            return int(row["id"])

    def get_user_profile(self, user_id: int | None = None) -> UserProfile:
        uid = user_id or self.get_default_user_id()
        with self.connect() as con:
            row = con.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
            if row is None:
                raise RuntimeError(f"User {uid} not found")
            return UserProfile(
                id=int(row["id"]),
                username=str(row["username"]),
                xp=int(row["xp"]),
                level=int(row["level"]),
                title=str(row["selected_title"]),
                current_streak=int(row["current_streak"]),
                longest_streak=int(row["longest_streak"]),
                last_break_date=row["last_break_date"],
                total_active_seconds=float(row["total_active_seconds"]),
                total_rest_seconds=float(row["total_rest_seconds"]),
                total_completed_breaks=int(row["total_completed_breaks"]),
                selected_theme=str(row["selected_theme"]),
                selected_title=str(row["selected_title"]),
            )

    def save_setting_kv(self, key: str, value: Any) -> None:
        now = datetime.now().isoformat(timespec="seconds")
        with self.connect() as con:
            con.execute(
                """
                INSERT INTO settings(key, value, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
                """,
                (key, str(value), now),
            )

    def sync_settings_dict(self, settings: dict[str, Any]) -> None:
        now = datetime.now().isoformat(timespec="seconds")
        with self.connect() as con:
            for k, v in settings.items():
                con.execute(
                    """
                    INSERT INTO settings(key, value, updated_at)
                    VALUES (?, ?, ?)
                    ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
                    """,
                    (k, str(v), now),
                )

    def log_sleep_event(
        self,
        event_type: str,
        details: str = "",
        duration_seconds: float = 0.0,
        user_id: int | None = None,
        created_at: str | None = None,
    ) -> int:
        uid = user_id or self.get_default_user_id()
        ts = created_at or datetime.now().isoformat(timespec="seconds")
        with self.connect() as con:
            cur = con.execute(
                """
                INSERT INTO sleep_events(user_id, event_type, created_at, details, duration_seconds)
                VALUES (?, ?, ?, ?, ?)
                """,
                (uid, event_type, ts, details, float(duration_seconds)),
            )
            return int(cur.lastrowid)

    def get_recent_sleep_events(self, limit: int = 20, user_id: int | None = None) -> list[dict[str, Any]]:
        uid = user_id or self.get_default_user_id()
        with self.connect() as con:
            rows = con.execute(
                """
                SELECT id, event_type, created_at, details, duration_seconds
                FROM sleep_events
                WHERE user_id = ?
                ORDER BY id DESC
                LIMIT ?
                """,
                (uid, limit),
            ).fetchall()
        return [dict(r) for r in rows]

    def start_usage_session(self, limit_minutes: int, user_id: int | None = None, started_at: str | None = None) -> int:
        uid = user_id or self.get_default_user_id()
        ts = started_at or datetime.now().isoformat(timespec="seconds")
        with self.connect() as con:
            cur = con.execute(
                """
                INSERT INTO usage_sessions(user_id, started_at, active_seconds, limit_minutes, completed)
                VALUES (?, ?, 0.0, ?, 0)
                """,
                (uid, ts, int(limit_minutes)),
            )
            return int(cur.lastrowid)

    def update_usage_session(
        self,
        session_id: int,
        active_seconds: float,
        completed: bool = False,
        ended_at: str | None = None,
    ) -> None:
        with self.connect() as con:
            con.execute(
                """
                UPDATE usage_sessions
                SET active_seconds = ?, completed = ?, ended_at = COALESCE(?, ended_at)
                WHERE id = ?
                """,
                (float(active_seconds), 1 if completed else 0, ended_at, session_id),
            )

    def record_active_delta(self, date_str: str, delta_seconds: float, user_id: int | None = None) -> None:
        if delta_seconds <= 0:
            return
        uid = user_id or self.get_default_user_id()
        with self.connect() as con:
            con.execute(
                "UPDATE users SET total_active_seconds = total_active_seconds + ? WHERE id = ?",
                (float(delta_seconds), uid),
            )
            con.execute(
                """
                INSERT INTO daily_statistics(date, user_id, active_seconds)
                VALUES (?, ?, ?)
                ON CONFLICT(date, user_id) DO UPDATE SET active_seconds = active_seconds + excluded.active_seconds
                """,
                (date_str, uid, float(delta_seconds)),
            )

    def record_break_session(
        self,
        started_at: datetime,
        ended_at: datetime,
        target_minutes: int,
        actual_seconds: float,
        qualifying: bool,
        trigger_type: str = "sleep",
        source_key: str | None = None,
        user_id: int | None = None,
    ) -> int | None:
        uid = user_id or self.get_default_user_id()
        day_str = ended_at.date().isoformat()
        with self.connect() as con:
            cur = con.execute(
                """
                INSERT OR IGNORE INTO break_sessions(
                    user_id, started_at, ended_at, target_minutes, actual_seconds, qualifying, trigger_type, source_key
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    uid,
                    started_at.isoformat(timespec="seconds"),
                    ended_at.isoformat(timespec="seconds"),
                    int(target_minutes),
                    float(actual_seconds),
                    1 if qualifying else 0,
                    trigger_type,
                    source_key,
                ),
            )
            if cur.rowcount == 0:
                return None
            break_id = int(cur.lastrowid)
            con.execute(
                """
                UPDATE users
                SET total_rest_seconds = total_rest_seconds + ?,
                    total_completed_breaks = total_completed_breaks + ?
                WHERE id = ?
                """,
                (float(actual_seconds), 1 if qualifying else 0, uid),
            )
            con.execute(
                """
                INSERT INTO daily_statistics(date, user_id, rest_seconds, completed_breaks)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(date, user_id) DO UPDATE SET
                    rest_seconds = rest_seconds + excluded.rest_seconds,
                    completed_breaks = completed_breaks + excluded.completed_breaks
                """,
                (day_str, uid, float(actual_seconds), 1 if qualifying else 0),
            )
            return break_id

    def reset_daily_statistics(self, date_str: str, user_id: int | None = None) -> None:
        uid = user_id or self.get_default_user_id()
        with self.connect() as con:
            con.execute(
                """
                UPDATE daily_statistics
                SET active_seconds = 0.0
                WHERE date = ? AND user_id = ?
                """,
                (date_str, uid),
            )

    def reset_all_statistics(self, user_id: int | None = None) -> None:
        """Reset cumulative statistics while keeping settings intact."""
        uid = user_id or self.get_default_user_id()
        with self.connect() as con:
            con.execute("DELETE FROM usage_sessions WHERE user_id = ?", (uid,))
            con.execute("DELETE FROM break_sessions WHERE user_id = ?", (uid,))
            con.execute("DELETE FROM sleep_events WHERE user_id = ?", (uid,))
            con.execute("DELETE FROM xp_transactions WHERE user_id = ?", (uid,))
            con.execute("DELETE FROM user_achievements WHERE user_id = ?", (uid,))
            con.execute("DELETE FROM daily_statistics WHERE user_id = ?", (uid,))
            con.execute(
                """
                UPDATE users
                SET xp = 0,
                    level = 1,
                    current_streak = 0,
                    longest_streak = 0,
                    last_break_date = NULL,
                    total_active_seconds = 0.0,
                    total_rest_seconds = 0.0,
                    total_completed_breaks = 0,
                    selected_title = 'Beginner'
                WHERE id = ?
                """,
                (uid,),
            )

    def close(self) -> None:
        if self._shared_mem_con is not None:
            self._shared_mem_con.close()
            self._shared_mem_con = None
