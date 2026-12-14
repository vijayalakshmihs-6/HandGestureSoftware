"""Recognition sessions and recognized gestures, kept per user for the activity feed and performance page.

Only labels, times and timing statistics are stored: never camera frames or landmarks.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from backend.database import Database

_SESSION_COLUMNS = (
    "id, profile_id, profile_name, source, started_at, ended_at, duration_s, frames, processed_frames, "
    "hand_frames, gestures, avg_fps, avg_latency_ms, p95_latency_ms, end_reason, error"
)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _session_row(row: Any) -> dict[str, Any]:
    processed = row["processed_frames"] or 0
    return {
        "id": row["id"],
        "profile_id": row["profile_id"],
        "profile_name": row["profile_name"],
        "source": row["source"],
        "started_at": row["started_at"],
        "ended_at": row["ended_at"],
        "duration_s": round(row["duration_s"] or 0.0, 1),
        "frames": row["frames"],
        "hand_frames": row["hand_frames"],
        "gestures": row["gestures"],
        "detection_rate": round(row["hand_frames"] / processed, 3) if processed else None,
        "avg_fps": row["avg_fps"],
        "avg_latency_ms": row["avg_latency_ms"],
        "p95_latency_ms": row["p95_latency_ms"],
        "end_reason": row["end_reason"] or ("running" if row["ended_at"] is None else "stopped"),
        "error": row["error"],
    }


class HistoryStore:
    def __init__(self, database: Database) -> None:
        self.database = database

    def start_session(self, user_id: str, profile_id: str, profile_name: str, source: str) -> str:
        session_id = str(uuid.uuid4())
        now = _now()
        with self.database.connection() as connection:
            connection.execute(
                """
                INSERT INTO recognition_sessions (id, user_id, profile_id, profile_name, source, started_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (session_id, user_id, profile_id, profile_name, source, now, now),
            )
        return session_id

    def update_session(
        self,
        session_id: str,
        metrics: dict[str, Any],
        *,
        ended: bool = False,
        end_reason: str | None = None,
        error: str | None = None,
    ) -> None:
        now = _now()
        with self.database.connection() as connection:
            connection.execute(
                """
                UPDATE recognition_sessions SET
                    updated_at = ?, ended_at = CASE WHEN ? THEN ? ELSE ended_at END,
                    duration_s = ?, frames = ?, processed_frames = ?, hand_frames = ?, gestures = ?,
                    avg_fps = ?, avg_latency_ms = ?, p95_latency_ms = ?,
                    end_reason = COALESCE(?, end_reason), error = COALESCE(?, error)
                WHERE id = ?
                """,
                (
                    now,
                    int(ended),
                    now,
                    float(metrics.get("uptime_s") or 0.0),
                    int(metrics.get("frames") or 0),
                    int(metrics.get("processed_frames") or 0),
                    int(metrics.get("hand_frames") or 0),
                    int(metrics.get("gestures") or 0),
                    metrics.get("avg_fps"),
                    metrics.get("avg_latency_ms"),
                    metrics.get("latency_p95_ms"),
                    end_reason,
                    error,
                    session_id,
                ),
            )

    def close_interrupted(self) -> int:
        """Mark sessions left open by a crash or a killed process. Returns how many there were."""
        with self.database.connection() as connection:
            closed = connection.execute(
                """
                UPDATE recognition_sessions SET ended_at = updated_at, end_reason = 'interrupted'
                WHERE ended_at IS NULL
                """
            )
            return closed.rowcount

    def record_gesture(self, user_id: str, event: dict[str, Any]) -> int:
        with self.database.connection() as connection:
            cursor = connection.execute(
                """
                INSERT INTO gesture_events
                    (user_id, session_id, profile_id, gesture_id, gesture_name, kind, handedness, confidence,
                     occurred_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    user_id,
                    event.get("session_id"),
                    event.get("profile_id"),
                    event["gesture_id"],
                    event["name"],
                    event["kind"],
                    event.get("handedness"),
                    event.get("confidence"),
                    event["timestamp"],
                ),
            )
            return int(cursor.lastrowid)

    def activity(self, user_id: str, limit: int = 50, before_id: int | None = None) -> list[dict[str, Any]]:
        with self.database.connection() as connection:
            rows = connection.execute(
                """
                SELECT id, session_id, profile_id, gesture_id, gesture_name, kind, handedness, confidence, occurred_at
                FROM gesture_events WHERE user_id = ? AND (? IS NULL OR id < ?)
                ORDER BY id DESC LIMIT ?
                """,
                (user_id, before_id, before_id, limit),
            ).fetchall()
        return [
            {
                "id": row["id"],
                "session_id": row["session_id"],
                "profile_id": row["profile_id"],
                "gesture_id": row["gesture_id"],
                "name": row["gesture_name"],
                "kind": row["kind"],
                "handedness": row["handedness"],
                "confidence": row["confidence"],
                "timestamp": row["occurred_at"],
            }
            for row in rows
        ]

    def sessions(self, user_id: str, limit: int = 20) -> list[dict[str, Any]]:
        with self.database.connection() as connection:
            rows = connection.execute(
                f"SELECT {_SESSION_COLUMNS} FROM recognition_sessions WHERE user_id = ? "
                "ORDER BY started_at DESC LIMIT ?",
                (user_id, limit),
            ).fetchall()
        return [_session_row(row) for row in rows]

    def summary(self, user_id: str, days: int, utc_offset_minutes: int = 0) -> dict[str, Any]:
        """Totals and per-day counts for the last `days` days, with days in the viewer's time zone."""
        offset = timedelta(minutes=utc_offset_minutes)
        local_today = (datetime.now(timezone.utc) + offset).date()
        first_day = local_today - timedelta(days=days - 1)
        since = (datetime.combine(first_day, datetime.min.time(), timezone.utc) - offset).isoformat()
        shift = f"{utc_offset_minutes:+d} minutes"
        with self.database.connection() as connection:
            totals = connection.execute(
                """
                SELECT COUNT(*) AS sessions, COALESCE(SUM(duration_s), 0) AS active_s,
                       COALESCE(SUM(processed_frames), 0) AS processed, COALESCE(SUM(hand_frames), 0) AS hands,
                       SUM(avg_fps * duration_s) / NULLIF(SUM(CASE WHEN avg_fps IS NOT NULL THEN duration_s END), 0)
                           AS avg_fps,
                       SUM(avg_latency_ms * processed_frames)
                           / NULLIF(SUM(CASE WHEN avg_latency_ms IS NOT NULL THEN processed_frames END), 0)
                           AS avg_latency_ms,
                       MAX(p95_latency_ms) AS worst_p95_latency_ms
                FROM recognition_sessions WHERE user_id = ? AND started_at >= ?
                """,
                (user_id, since),
            ).fetchone()
            gesture_total = connection.execute(
                "SELECT COUNT(*) FROM gesture_events WHERE user_id = ? AND occurred_at >= ?", (user_id, since)
            ).fetchone()[0]
            per_day_gestures = {
                row["day"]: row["count"]
                for row in connection.execute(
                    """
                    SELECT date(occurred_at, ?) AS day, COUNT(*) AS count FROM gesture_events
                    WHERE user_id = ? AND occurred_at >= ? GROUP BY day
                    """,
                    (shift, user_id, since),
                )
            }
            per_day_sessions = {
                row["day"]: (row["count"], row["active_s"])
                for row in connection.execute(
                    """
                    SELECT date(started_at, ?) AS day, COUNT(*) AS count, SUM(duration_s) AS active_s
                    FROM recognition_sessions WHERE user_id = ? AND started_at >= ? GROUP BY day
                    """,
                    (shift, user_id, since),
                )
            }
            top = connection.execute(
                """
                SELECT gesture_id, MAX(gesture_name) AS name, MAX(kind) AS kind, COUNT(*) AS count
                FROM gesture_events WHERE user_id = ? AND occurred_at >= ?
                GROUP BY gesture_id ORDER BY count DESC, name LIMIT 8
                """,
                (user_id, since),
            ).fetchall()
            by_hour = {
                int(row["hour"]): row["count"]
                for row in connection.execute(
                    """
                    SELECT CAST(strftime('%H', occurred_at, ?) AS INTEGER) AS hour, COUNT(*) AS count
                    FROM gesture_events WHERE user_id = ? AND occurred_at >= ? GROUP BY hour
                    """,
                    (shift, user_id, since),
                )
            }
        daily = []
        for index in range(days):
            day = (first_day + timedelta(days=index)).isoformat()
            sessions, active_s = per_day_sessions.get(day, (0, 0.0))
            daily.append(
                {
                    "date": day,
                    "gestures": per_day_gestures.get(day, 0),
                    "sessions": sessions,
                    "active_s": round(active_s or 0.0, 1),
                }
            )
        processed = totals["processed"]
        return {
            "days": days,
            "since": since,
            "sessions": totals["sessions"],
            "active_s": round(totals["active_s"], 1),
            "gestures": gesture_total,
            "detection_rate": round(totals["hands"] / processed, 3) if processed else None,
            "avg_fps": round(totals["avg_fps"], 1) if totals["avg_fps"] is not None else None,
            "avg_latency_ms": round(totals["avg_latency_ms"], 1) if totals["avg_latency_ms"] is not None else None,
            "worst_p95_latency_ms": totals["worst_p95_latency_ms"],
            "daily": daily,
            "top_gestures": [
                {"gesture_id": row["gesture_id"], "name": row["name"], "kind": row["kind"], "count": row["count"]}
                for row in top
            ],
            "by_hour": [by_hour.get(hour, 0) for hour in range(24)],
        }

    def clear(self, user_id: str) -> dict[str, int]:
        with self.database.connection() as connection:
            gestures = connection.execute("DELETE FROM gesture_events WHERE user_id = ?", (user_id,)).rowcount
            sessions = connection.execute(
                "DELETE FROM recognition_sessions WHERE user_id = ? AND ended_at IS NOT NULL", (user_id,)
            ).rowcount
        return {"gestures": gestures, "sessions": sessions}

    def prune(self, retention_days: int) -> None:
        cutoff = (datetime.now(timezone.utc) - timedelta(days=retention_days)).isoformat()
        with self.database.connection() as connection:
            connection.execute("DELETE FROM gesture_events WHERE occurred_at < ?", (cutoff,))
            connection.execute(
                "DELETE FROM recognition_sessions WHERE ended_at IS NOT NULL AND started_at < ?", (cutoff,)
            )
