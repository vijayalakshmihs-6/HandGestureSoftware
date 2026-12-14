"""Password hashing and revocable, cookie-backed authentication sessions."""

from __future__ import annotations

import hashlib
import hmac
import secrets
import sqlite3
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

from backend.database import Database

PASSWORD_ITERATIONS = 600_000
SESSION_DAYS = 30
# Recording every request would turn each status poll into a write; once a minute is enough for "last active".
_LAST_SEEN_RESOLUTION = timedelta(minutes=1)
_MAX_USER_AGENT = 300


class AccountAlreadyExists(ValueError):
    """Raised when an account email is already registered."""


class InvalidCredentials(ValueError):
    """Raised when login credentials do not match an account."""

class SessionNotFound(LookupError):
    """Raised when a session to sign out does not belong to the user."""


@dataclass(frozen=True)
class AuthenticatedUser:
    id: str
    email: str
    display_name: str
    created_at: str
    session_id: str = ""


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _hash_password(password: str, salt: bytes, iterations: int = PASSWORD_ITERATIONS) -> bytes:
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)


def _session_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()

def validate_desktop_password(password: str) -> str:
    if len(password) < 8:
        raise ValueError("Password must contain at least 8 characters.")
    if not any(char.isupper() for char in password):
        raise ValueError("Password must contain at least one uppercase letter.")
    if not any(not char.isalnum() and not char.isspace() for char in password):
        raise ValueError("Password must contain at least one special symbol.")
    return password


def _new_password_columns(password: str) -> tuple[str, str, int]:
    salt = secrets.token_bytes(16)
    return salt.hex(), _hash_password(password, salt).hex(), PASSWORD_ITERATIONS


def _password_matches(row: sqlite3.Row | None, password: str) -> bool:
    # Hash even for an unknown email, so response time does not reveal which emails have accounts.
    salt = bytes.fromhex(row["password_salt"]) if row else b"owlnyx-auth-dummy-salt"
    expected = bytes.fromhex(row["password_hash"]) if row else bytes(32)
    iterations = int(row["password_iterations"]) if row else PASSWORD_ITERATIONS
    actual = _hash_password(password, salt, max(iterations, 1))
    return row is not None and hmac.compare_digest(actual, expected)


class AuthStore:
    def __init__(self, database: Database) -> None:
        self.database = database

    def register(self, email: str, display_name: str, password: str) -> AuthenticatedUser:
        user = AuthenticatedUser(
            id=str(uuid.uuid4()),
            email=email.strip().casefold(),
            display_name=display_name.strip(),
            created_at=_utc_now().isoformat(),
        )
        salt_hex, hash_hex, iterations = _new_password_columns(password)
        try:
            with self.database.connection() as connection:
                connection.execute(
                    """
                    INSERT INTO users
                        (id, email, display_name, password_salt, password_hash, password_iterations, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        user.id,
                        user.email,
                        user.display_name,
                        salt_hex,
                        hash_hex,
                        iterations,
                        user.created_at,
                    ),
                )
        except sqlite3.IntegrityError as exc:
            raise AccountAlreadyExists("An account with this email already exists.") from exc
        return user

    def login(self, email: str, password: str) -> AuthenticatedUser:
        with self.database.connection() as connection:
            row = connection.execute(
                "SELECT * FROM users WHERE email = ? COLLATE NOCASE",
                (email.strip().casefold(),),
            ).fetchone()
        if not _password_matches(row, password):
            raise InvalidCredentials("Email or password is incorrect.")
        if int(row["password_iterations"]) < PASSWORD_ITERATIONS:
            # Older hashes are upgraded while the password is at hand.
            self._store_password(row["id"], password)
        return AuthenticatedUser(row["id"], row["email"], row["display_name"], row["created_at"])

    def reset_password_locally(self, email: str, new_password: str) -> bool:
        """Reset a password from the local console and revoke every session."""
        validate_desktop_password(new_password)
        normalized_email = email.strip().casefold()
        salt_hex, hash_hex, iterations = _new_password_columns(new_password)
        with self.database.connection() as connection:
            user = connection.execute(
                "SELECT id FROM users WHERE email = ? COLLATE NOCASE", (normalized_email,)
            ).fetchone()
            if user is None:
                return False
            connection.execute(
                """
                UPDATE users
                SET password_salt = ?, password_hash = ?, password_iterations = ?
                WHERE id = ?
                """,
                (salt_hex, hash_hex, iterations, user["id"]),
            )
            connection.execute("DELETE FROM sessions WHERE user_id = ?", (user["id"],))
        return True

    def verify_password(self, user_id: str, password: str) -> bool:
        with self.database.connection() as connection:
            row = connection.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        return _password_matches(row, password)

    def change_password(self, user_id: str, current: str, new: str, keep_session_id: str) -> int:
        """Set a new password and sign out every other session. Returns how many were signed out."""
        if not self.verify_password(user_id, current):
            raise InvalidCredentials("Your current password is incorrect.")
        self._store_password(user_id, new)
        with self.database.connection() as connection:
            removed = connection.execute(
                "DELETE FROM sessions WHERE user_id = ? AND public_id != ?", (user_id, keep_session_id)
            )
            return removed.rowcount

    def update_name(self, user_id: str, display_name: str) -> AuthenticatedUser:
        with self.database.connection() as connection:
            connection.execute("UPDATE users SET display_name = ? WHERE id = ?", (display_name.strip(), user_id))
            row = connection.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        return AuthenticatedUser(row["id"], row["email"], row["display_name"], row["created_at"])

    def delete_account(self, user_id: str, password: str) -> None:
        if not self.verify_password(user_id, password):
            raise InvalidCredentials("Your password is incorrect.")
        with self.database.connection() as connection:
            # Profiles, gestures, mappings, sessions and history all cascade from the user row.
            connection.execute("DELETE FROM users WHERE id = ?", (user_id,))

    def _store_password(self, user_id: str, password: str) -> None:
        salt_hex, hash_hex, iterations = _new_password_columns(password)
        with self.database.connection() as connection:
            connection.execute(
                "UPDATE users SET password_salt = ?, password_hash = ?, password_iterations = ? WHERE id = ?",
                (salt_hex, hash_hex, iterations, user_id),
            )

    def create_session(self, user_id: str, user_agent: str = "") -> tuple[str, str]:
        token = secrets.token_urlsafe(32)
        now = _utc_now()
        expires_at = (now + timedelta(days=SESSION_DAYS)).isoformat()
        with self.database.connection() as connection:
            connection.execute("DELETE FROM sessions WHERE expires_at <= ?", (now.isoformat(),))
            connection.execute(
                """
                INSERT INTO sessions (token_hash, user_id, expires_at, created_at, public_id, user_agent, last_seen_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    _session_hash(token),
                    user_id,
                    expires_at,
                    now.isoformat(),
                    secrets.token_hex(8),
                    user_agent[:_MAX_USER_AGENT],
                    now.isoformat(),
                ),
            )
        return token, expires_at

    def user_for_session(self, token: str | None) -> AuthenticatedUser | None:
        if not token:
            return None
        token_hash = _session_hash(token)
        now = _utc_now()
        with self.database.connection() as connection:
            row = connection.execute(
                """
                SELECT users.id, users.email, users.display_name, users.created_at,
                       sessions.expires_at, sessions.public_id, sessions.last_seen_at
                FROM sessions JOIN users ON users.id = sessions.user_id
                WHERE sessions.token_hash = ?
                """,
                (token_hash,),
            ).fetchone()
            if row is None:
                return None
            if datetime.fromisoformat(row["expires_at"]) <= now:
                connection.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash,))
                return None
            last_seen = row["last_seen_at"]
            if last_seen is None or datetime.fromisoformat(last_seen) <= now - _LAST_SEEN_RESOLUTION:
                connection.execute(
                    "UPDATE sessions SET last_seen_at = ? WHERE token_hash = ?", (now.isoformat(), token_hash)
                )
        return AuthenticatedUser(
            row["id"], row["email"], row["display_name"], row["created_at"], row["public_id"] or ""
        )

    def list_sessions(self, user_id: str, current_session_id: str = "") -> list[dict[str, Any]]:
        with self.database.connection() as connection:
            rows = connection.execute(
                """
                SELECT public_id, created_at, last_seen_at, expires_at, user_agent FROM sessions
                WHERE user_id = ? AND expires_at > ? ORDER BY COALESCE(last_seen_at, created_at) DESC
                """,
                (user_id, _utc_now().isoformat()),
            ).fetchall()
        return [
            {
                "id": row["public_id"],
                "created_at": row["created_at"],
                "last_seen_at": row["last_seen_at"] or row["created_at"],
                "expires_at": row["expires_at"],
                "user_agent": row["user_agent"],
                "current": row["public_id"] == current_session_id,
            }
            for row in rows
        ]

    def revoke_session_id(self, user_id: str, public_id: str) -> None:
        with self.database.connection() as connection:
            removed = connection.execute(
                "DELETE FROM sessions WHERE user_id = ? AND public_id = ?", (user_id, public_id)
            )
        if removed.rowcount == 0:
            raise SessionNotFound("That session was not found.")

    def revoke_other_sessions(self, user_id: str, keep_session_id: str) -> int:
        with self.database.connection() as connection:
            removed = connection.execute(
                "DELETE FROM sessions WHERE user_id = ? AND public_id != ?", (user_id, keep_session_id)
            )
            return removed.rowcount

    def revoke_session(self, token: str | None) -> None:
        if not token:
            return
        with self.database.connection() as connection:
            connection.execute("DELETE FROM sessions WHERE token_hash = ?", (_session_hash(token),))
