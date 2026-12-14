"""SQLite connection and schema management for Owlnyx."""

from __future__ import annotations

import sqlite3
import threading
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path

from backend.settings import env
from config import ROOT

DEFAULT_DATABASE_PATH = ROOT / "user_data" / "owlnyx.sqlite3"
SCHEMA_VERSION = 3

_SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    email TEXT NOT NULL COLLATE NOCASE UNIQUE,
    display_name TEXT NOT NULL,
    password_salt TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    password_iterations INTEGER NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    expires_at TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions(user_id);

CREATE TABLE IF NOT EXISTS profiles (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name TEXT NOT NULL COLLATE NOCASE,
    settings_json TEXT NOT NULL,
    is_active INTEGER NOT NULL DEFAULT 0 CHECK (is_active IN (0, 1)),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(user_id, name)
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_profiles_one_active
    ON profiles(user_id) WHERE is_active = 1;
CREATE INDEX IF NOT EXISTS idx_profiles_user ON profiles(user_id);

CREATE TABLE IF NOT EXISTS gestures (
    id TEXT PRIMARY KEY,
    profile_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    name TEXT NOT NULL COLLATE NOCASE,
    template_json TEXT NOT NULL,
    threshold REAL NOT NULL CHECK (threshold > 0),
    enabled INTEGER NOT NULL DEFAULT 1 CHECK (enabled IN (0, 1)),
    hold_frames INTEGER NOT NULL DEFAULT 8 CHECK (hold_frames BETWEEN 1 AND 120),
    cooldown_s REAL NOT NULL DEFAULT 1.0 CHECK (cooldown_s >= 0),
    outline_json TEXT NOT NULL DEFAULT '[]',
    pose_id TEXT NOT NULL DEFAULT '',
    sample_count INTEGER NOT NULL DEFAULT 0 CHECK (sample_count >= 0),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(profile_id, name)
);
CREATE INDEX IF NOT EXISTS idx_gestures_profile ON gestures(profile_id);

CREATE TABLE IF NOT EXISTS action_mappings (
    id TEXT PRIMARY KEY,
    profile_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    gesture_id TEXT NOT NULL,
    action_type TEXT NOT NULL,
    action_config_json TEXT NOT NULL,
    enabled INTEGER NOT NULL DEFAULT 0 CHECK (enabled IN (0, 1)),
    updated_at TEXT NOT NULL,
    UNIQUE(profile_id, gesture_id)
);
CREATE INDEX IF NOT EXISTS idx_action_mappings_profile ON action_mappings(profile_id);

CREATE TABLE IF NOT EXISTS recognition_sessions (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    profile_id TEXT,
    profile_name TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT 'camera',
    started_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    ended_at TEXT,
    duration_s REAL NOT NULL DEFAULT 0,
    frames INTEGER NOT NULL DEFAULT 0,
    processed_frames INTEGER NOT NULL DEFAULT 0,
    hand_frames INTEGER NOT NULL DEFAULT 0,
    gestures INTEGER NOT NULL DEFAULT 0,
    avg_fps REAL,
    avg_latency_ms REAL,
    p95_latency_ms REAL,
    end_reason TEXT,
    error TEXT
);
CREATE INDEX IF NOT EXISTS idx_recognition_sessions_user ON recognition_sessions(user_id, started_at);

CREATE TABLE IF NOT EXISTS gesture_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    session_id TEXT REFERENCES recognition_sessions(id) ON DELETE CASCADE,
    profile_id TEXT,
    gesture_id TEXT NOT NULL,
    gesture_name TEXT NOT NULL,
    kind TEXT NOT NULL,
    handedness TEXT,
    confidence REAL,
    occurred_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_gesture_events_user ON gesture_events(user_id, occurred_at);
CREATE INDEX IF NOT EXISTS idx_gesture_events_session ON gesture_events(session_id);
"""

# Columns added after the first release. Each is added only if it is missing, so this is safe to run on any copy.
_ADDED_COLUMNS = {
    "gestures": {"sample_count": "INTEGER NOT NULL DEFAULT 0"},
    "sessions": {
        "public_id": "TEXT",
        "user_agent": "TEXT NOT NULL DEFAULT ''",
        "last_seen_at": "TEXT",
    },
}


class Database:
    def __init__(self, path: Path | None = None) -> None:
        configured_path = env("DATABASE_PATH")
        self.path = Path(configured_path) if path is None and configured_path else path or DEFAULT_DATABASE_PATH
        self._initialize_lock = threading.Lock()
        self.initialize()

    @contextmanager
    def connection(self) -> Generator[sqlite3.Connection, None, None]:
        connection = sqlite3.connect(str(self.path), timeout=20)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def initialize(self) -> None:
        with self._initialize_lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.connection() as connection:
                connection.execute("PRAGMA journal_mode = WAL")
                connection.executescript(_SCHEMA)
                connection.execute("DROP TABLE IF EXISTS email_codes")
                for table, columns in _ADDED_COLUMNS.items():
                    existing = {row["name"] for row in connection.execute(f"PRAGMA table_info({table})")}
                    for column, definition in columns.items():
                        if column not in existing:
                            connection.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
                # Sessions from before public ids existed get one, so they can be listed and signed out.
                for row in connection.execute("SELECT token_hash FROM sessions WHERE public_id IS NULL").fetchall():
                    connection.execute(
                        "UPDATE sessions SET public_id = ? WHERE token_hash = ?",
                        (row["token_hash"][:16], row["token_hash"]),
                    )
                connection.execute(
                    "CREATE UNIQUE INDEX IF NOT EXISTS idx_sessions_public_id ON sessions(public_id)"
                )
                connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
