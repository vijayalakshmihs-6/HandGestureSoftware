"""SQLite-backed profiles, enrolled gestures, and inert action mappings."""

from __future__ import annotations

import copy
import json
import math
import sqlite3
import uuid
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from backend.catalog import known_gesture_ids
from backend.database import Database
from backend.mappings import describe_action, desktop_binding_key, normalize_action, to_steps
from config import ROOT
from gesture_control.profile import (
    BUILTINS,
    CustomGesture,
    Profile,
    default_bindings,
    new_custom_id,
    profile_from_dict,
)

PROFILE_DIR = ROOT / "user_data" / "owlnyx_profiles"
_LEGACY_USER_ID = "00000000-0000-0000-0000-000000000001"
EXPORT_FORMAT = "owlnyx-profile"
EXPORT_VERSION = 1
FEATURE_LENGTH = 13  # len(custom_gestures.pose_features(...))
MAX_PROFILES = 50
MAX_GESTURES = 50
MAX_MAPPINGS = 200
MAX_MAPPING_JSON = 16_384


class ProfileNotFoundError(LookupError):
    """Raised when a requested profile is not owned by the authenticated user."""


class ProfileConflictError(ValueError):
    """Raised when a profile or mapping operation conflicts with stored data."""


class ProfileStorageError(RuntimeError):
    """Raised when persisted profile data is invalid or cannot be written."""


@dataclass
class StoredProfile:
    id: str
    name: str
    profile: Profile
    user_id: str = ""
    created_at: str = ""
    updated_at: str = ""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _profile_settings(profile: Profile) -> str:
    data = asdict(profile)
    for binding in data["bindings"].values():
        binding["steps"] = []
    for gesture in data["custom"]:
        gesture["steps"] = []
    data["custom"] = []
    data["apps"] = []
    return json.dumps(data, separators=(",", ":"), allow_nan=False)


def _clean_name(name: str) -> str:
    clean = name.strip()
    if not clean:
        raise ValueError("Profile name cannot be blank.")
    if len(clean) > 64:
        raise ValueError("Profile name cannot exceed 64 characters.")
    return clean


def _finite(value: Any, field: str, low: float, high: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{field} must be a number.")
    if not low <= float(value) <= high:
        raise ValueError(f"{field} must be between {low:g} and {high:g}.")
    return float(value)


def _whole(value: Any, field: str, low: int, high: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        raise ValueError(f"{field} must be a whole number from {low} to {high}.")
    return value


class ProfileStore:
    def __init__(
        self,
        directory: Path = PROFILE_DIR,
        database: Database | None = None,
    ) -> None:
        self.directory = directory
        if database is not None:
            self.database = database
        elif directory == PROFILE_DIR:
            self.database = Database()
        else:
            self.database = Database(directory / "owlnyx.sqlite3")

    def ensure_default(self, user_id: str = _LEGACY_USER_ID) -> None:
        with self.database.connection() as connection:
            self._ensure_owner(connection, user_id)
            exists = connection.execute(
                "SELECT 1 FROM profiles WHERE user_id = ? LIMIT 1", (user_id,)
            ).fetchone()
            if exists:
                return
            now = _now()
            profile_id = "default" if user_id == _LEGACY_USER_ID else str(uuid.uuid4())
            connection.execute(
                """
                INSERT INTO profiles (id, user_id, name, settings_json, is_active, created_at, updated_at)
                VALUES (?, ?, 'Default', ?, 1, ?, ?)
                """,
                (profile_id, user_id, _profile_settings(Profile()), now, now),
            )

    def list(self, user_id: str = _LEGACY_USER_ID) -> list[StoredProfile]:
        with self.database.connection() as connection:
            rows = connection.execute(
                "SELECT * FROM profiles WHERE user_id = ? ORDER BY created_at, id", (user_id,)
            ).fetchall()
            return [self._stored(connection, row) for row in rows]

    def get(self, profile_id: str, user_id: str = _LEGACY_USER_ID) -> StoredProfile:
        with self.database.connection() as connection:
            row = connection.execute(
                "SELECT * FROM profiles WHERE id = ? AND user_id = ?", (profile_id, user_id)
            ).fetchone()
            if row is None:
                raise ProfileNotFoundError(f"Profile '{profile_id}' was not found.")
            return self._stored(connection, row)

    def active(self, user_id: str = _LEGACY_USER_ID) -> StoredProfile:
        with self.database.connection() as connection:
            row = connection.execute(
                "SELECT * FROM profiles WHERE user_id = ? AND is_active = 1", (user_id,)
            ).fetchone()
            if row is not None:
                return self._stored(connection, row)
        self.ensure_default(user_id)
        with self.database.connection() as connection:
            row = connection.execute(
                "SELECT * FROM profiles WHERE user_id = ? AND is_active = 1", (user_id,)
            ).fetchone()
            if row is None:
                raise ProfileStorageError("The user's active profile could not be created.")
            return self._stored(connection, row)

    def create(self, name: str, user_id: str = _LEGACY_USER_ID, profile: Profile | None = None) -> StoredProfile:
        clean_name = _clean_name(name)
        stored = StoredProfile(str(uuid.uuid4()), clean_name, profile or Profile(), user_id)
        now = _now()
        try:
            with self.database.connection() as connection:
                self._ensure_owner(connection, user_id)
                count = connection.execute("SELECT COUNT(*) FROM profiles WHERE user_id = ?", (user_id,)).fetchone()
                if count[0] >= MAX_PROFILES:
                    raise ProfileConflictError(f"You can have up to {MAX_PROFILES} profiles. Delete one first.")
                connection.execute(
                    """
                    INSERT INTO profiles (id, user_id, name, settings_json, is_active, created_at, updated_at)
                    VALUES (?, ?, ?, ?, 0, ?, ?)
                    """,
                    (stored.id, user_id, clean_name, _profile_settings(stored.profile), now, now),
                )
        except sqlite3.IntegrityError as exc:
            raise ProfileConflictError("A profile with this name already exists.") from exc
        stored.created_at = stored.updated_at = now
        if stored.profile.custom:
            self.save(stored, user_id)
        return stored

    def unique_name(self, base: str, user_id: str) -> str:
        """base, or "base (2)" and so on if that is taken."""
        base = _clean_name(base)[:56]
        with self.database.connection() as connection:
            taken = {
                row["name"].casefold()
                for row in connection.execute("SELECT name FROM profiles WHERE user_id = ?", (user_id,))
            }
        if base.casefold() not in taken:
            return base
        number = 2
        while f"{base} ({number})".casefold() in taken:
            number += 1
        return f"{base} ({number})"

    def duplicate(self, profile_id: str, user_id: str, name: str | None = None) -> StoredProfile:
        source = self.get(profile_id, user_id)
        profile = copy.deepcopy(source.profile)
        new_ids = {}
        for gesture in profile.custom:
            new_ids[gesture.id] = new_custom_id()
            gesture.id = new_ids[gesture.id]
        copy_name = self.unique_name(name or f"{source.name} copy", user_id)
        stored = self.create(copy_name, user_id, profile)
        for mapping in self.list_mappings(profile_id, user_id):
            self.set_mapping(
                stored.id,
                new_ids.get(mapping["gesture_id"], mapping["gesture_id"]),
                mapping["action_type"],
                mapping["action_config"],
                mapping["enabled"],
                user_id,
            )
        return self.get(stored.id, user_id)

    def activate(self, profile_id: str, user_id: str = _LEGACY_USER_ID) -> StoredProfile:
        with self.database.connection() as connection:
            row = connection.execute(
                "SELECT * FROM profiles WHERE id = ? AND user_id = ?", (profile_id, user_id)
            ).fetchone()
            if row is None:
                raise ProfileNotFoundError(f"Profile '{profile_id}' was not found.")
            connection.execute("UPDATE profiles SET is_active = 0 WHERE user_id = ?", (user_id,))
            connection.execute(
                "UPDATE profiles SET is_active = 1, updated_at = ? WHERE id = ? AND user_id = ?",
                (_now(), profile_id, user_id),
            )
            updated = connection.execute("SELECT * FROM profiles WHERE id = ?", (profile_id,)).fetchone()
            return self._stored(connection, updated)

    def save(self, stored: StoredProfile, user_id: str | None = None) -> None:
        owner_id = user_id or stored.user_id or _LEGACY_USER_ID
        if not stored.name.strip() or len(stored.name.strip()) > 64:
            raise ValueError("Profile name must contain 1 to 64 characters.")
        stored.name = stored.name.strip()
        try:
            with self.database.connection() as connection:
                row = connection.execute(
                    "SELECT id FROM profiles WHERE id = ? AND user_id = ?", (stored.id, owner_id)
                ).fetchone()
                if row is None:
                    raise ProfileNotFoundError(f"Profile '{stored.id}' was not found.")
                now = _now()
                connection.execute(
                    "UPDATE profiles SET name = ?, settings_json = ?, updated_at = ? WHERE id = ? AND user_id = ?",
                    (stored.name, _profile_settings(stored.profile), now, stored.id, owner_id),
                )
                stored.updated_at = now
                existing = {
                    row["id"]
                    for row in connection.execute(
                        "SELECT id FROM gestures WHERE profile_id = ?", (stored.id,)
                    ).fetchall()
                }
                current = {gesture.id for gesture in stored.profile.custom}
                if len(current) != len(stored.profile.custom):
                    raise ProfileConflictError("Gesture ids must be unique within a profile.")
                if len(current) > MAX_GESTURES:
                    raise ProfileConflictError(f"A profile can hold up to {MAX_GESTURES} of your own gestures.")
                removed = existing - current
                if removed:
                    # Removed first, so a new gesture can reuse the name of one that was just deleted.
                    placeholders = ",".join("?" for _ in removed)
                    connection.execute(
                        f"DELETE FROM action_mappings WHERE profile_id = ? AND gesture_id IN ({placeholders})",
                        (stored.id, *removed),
                    )
                    connection.execute(
                        f"DELETE FROM gestures WHERE profile_id = ? AND id IN ({placeholders})",
                        (stored.id, *removed),
                    )
                for gesture in stored.profile.custom:
                    values = (
                        stored.id,
                        gesture.name.strip(),
                        json.dumps(gesture.template, allow_nan=False),
                        float(gesture.threshold),
                        int(gesture.enabled),
                        int(gesture.hold_frames),
                        float(gesture.cooldown_s),
                        json.dumps(gesture.outline, allow_nan=False),
                        gesture.pose_id,
                        max(0, int(gesture.sample_count)),
                        now,
                    )
                    if gesture.id in existing:
                        connection.execute(
                            """
                            UPDATE gestures SET profile_id = ?, name = ?, template_json = ?, threshold = ?,
                                enabled = ?, hold_frames = ?, cooldown_s = ?, outline_json = ?, pose_id = ?,
                                sample_count = ?, updated_at = ? WHERE id = ? AND profile_id = ?
                            """,
                            (*values, gesture.id, stored.id),
                        )
                    else:
                        connection.execute(
                            """
                            INSERT INTO gestures
                                (profile_id, name, template_json, threshold, enabled, hold_frames, cooldown_s,
                                 outline_json, pose_id, sample_count, updated_at, id, created_at)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                            """,
                            (*values, gesture.id, now),
                        )
        except sqlite3.IntegrityError as exc:
            raise ProfileConflictError("A profile or gesture with that name already exists.") from exc
        except (OSError, TypeError, ValueError) as exc:
            if isinstance(exc, (ProfileConflictError, ProfileNotFoundError)):
                raise
            raise ProfileStorageError(f"Could not save profile '{stored.id}': {exc}") from exc

    def delete(self, profile_id: str, user_id: str = _LEGACY_USER_ID) -> str:
        with self.database.connection() as connection:
            rows = connection.execute(
                "SELECT id, is_active FROM profiles WHERE user_id = ? ORDER BY created_at, id", (user_id,)
            ).fetchall()
            selected = next((row for row in rows if row["id"] == profile_id), None)
            if selected is None:
                raise ProfileNotFoundError(f"Profile '{profile_id}' was not found.")
            if len(rows) <= 1:
                raise ProfileConflictError("The last profile cannot be deleted.")
            connection.execute("DELETE FROM profiles WHERE id = ? AND user_id = ?", (profile_id, user_id))
            if selected["is_active"]:
                replacement = next(row for row in rows if row["id"] != profile_id)
                connection.execute(
                    "UPDATE profiles SET is_active = 1, updated_at = ? WHERE id = ? AND user_id = ?",
                    (_now(), replacement["id"], user_id),
                )
                return replacement["id"]
            return next(row["id"] for row in rows if row["is_active"])

    def list_mappings(self, profile_id: str, user_id: str) -> list[dict[str, Any]]:
        with self.database.connection() as connection:
            self._require_profile(connection, profile_id, user_id)
            rows = connection.execute(
                "SELECT * FROM action_mappings WHERE profile_id = ? ORDER BY gesture_id",
                (profile_id,),
            ).fetchall()
            return [self._mapping(row) for row in rows]

    def set_mapping(
        self,
        profile_id: str,
        gesture_id: str,
        action_type: str,
        action_config: dict[str, Any],
        enabled: bool,
        user_id: str,
    ) -> dict[str, Any]:
        with self.database.connection() as connection:
            profile_row = self._require_profile(connection, profile_id, user_id)
            profile = self._stored(connection, profile_row).profile
            if gesture_id not in known_gesture_ids(profile):
                raise ProfileNotFoundError(f"Gesture '{gesture_id}' was not found in this profile.")
            action_type = action_type.strip()
            config = normalize_action(action_type, action_config)
            try:
                config_json = json.dumps(config, allow_nan=False)
            except (TypeError, ValueError) as exc:
                raise ValueError("Action configuration must be valid JSON.") from exc
            if len(config_json) > MAX_MAPPING_JSON:
                raise ValueError("Action configuration cannot exceed 16 KB.")
            row = connection.execute(
                "SELECT id FROM action_mappings WHERE profile_id = ? AND gesture_id = ?",
                (profile_id, gesture_id),
            ).fetchone()
            mapping_id = row["id"] if row is not None else str(uuid.uuid4())
            connection.execute(
                """
                INSERT INTO action_mappings
                    (id, profile_id, gesture_id, action_type, action_config_json, enabled, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(profile_id, gesture_id) DO UPDATE SET
                    action_type = excluded.action_type,
                    action_config_json = excluded.action_config_json,
                    enabled = excluded.enabled,
                    updated_at = excluded.updated_at
                """,
                (mapping_id, profile_id, gesture_id, action_type, config_json, int(enabled), _now()),
            )
            saved = connection.execute(
                "SELECT * FROM action_mappings WHERE profile_id = ? AND gesture_id = ?",
                (profile_id, gesture_id),
            ).fetchone()
            return self._mapping(saved)

    def delete_mapping(self, profile_id: str, gesture_id: str, user_id: str) -> None:
        with self.database.connection() as connection:
            self._require_profile(connection, profile_id, user_id)
            deleted = connection.execute(
                "DELETE FROM action_mappings WHERE profile_id = ? AND gesture_id = ?",
                (profile_id, gesture_id),
            )
            if deleted.rowcount == 0:
                raise ProfileNotFoundError(f"Mapping for gesture '{gesture_id}' was not found.")

    def export(self, profile_id: str, user_id: str) -> dict[str, Any]:
        """A portable copy of a profile: settings, your gestures' templates (never camera images) and mappings."""
        stored = self.get(profile_id, user_id)
        profile = stored.profile
        return {
            "format": EXPORT_FORMAT,
            "version": EXPORT_VERSION,
            "exported_at": _now(),
            "name": stored.name,
            "settings": {
                "swipe_distance": profile.general.swipe_distance,
                "show_preview": profile.general.show_preview,
                "practice_mode": profile.general.practice_mode,
            },
            "bindings": {
                key: {"enabled": binding.enabled, "hold_frames": binding.hold_frames, "cooldown_s": binding.cooldown_s}
                for key, binding in profile.bindings.items()
            },
            "gestures": [
                {
                    "ref": gesture.id,
                    "name": gesture.name,
                    "template": gesture.template,
                    "threshold": gesture.threshold,
                    "enabled": gesture.enabled,
                    "hold_frames": gesture.hold_frames,
                    "cooldown_s": gesture.cooldown_s,
                    "outline": gesture.outline,
                    "sample_count": gesture.sample_count,
                }
                for gesture in profile.custom
                if not gesture.pose_id
            ],
            "mappings": [
                {
                    "gesture": mapping["gesture_id"],
                    "action_type": mapping["action_type"],
                    "action_config": mapping["action_config"],
                    "enabled": mapping["enabled"],
                }
                for mapping in self.list_mappings(profile_id, user_id)
            ],
        }

    def import_profile(self, data: Any, user_id: str, name: str | None = None) -> StoredProfile:
        """Create a new profile from an export. Everything is checked before anything is written."""
        profile, mappings, imported_name = parse_export(data)
        stored = self.create(self.unique_name(name or imported_name, user_id), user_id, profile)
        try:
            for gesture_id, action_type, config, enabled in mappings:
                self.set_mapping(stored.id, gesture_id, action_type, config, enabled, user_id)
        except Exception:
            self.delete(stored.id, user_id)
            raise
        return self.get(stored.id, user_id)

    def desktop_settings(self, profile_id: str, user_id: str) -> dict[str, Any]:
        """The profile in the desktop app's settings.json format, with mappings turned into its steps.

        Permissions are left at the desktop defaults: anything that needs one that is off, such as typing text,
        shows in the desktop app as needing permission instead of running.
        """
        stored = self.get(profile_id, user_id)
        profile = copy.deepcopy(stored.profile)
        defaults = default_bindings()
        for key, binding in profile.bindings.items():
            binding.steps = copy.deepcopy(defaults[key].steps)
        for mapping in self.list_mappings(profile_id, user_id):
            if not mapping["enabled"]:
                continue
            steps = to_steps(mapping["action_type"], mapping["action_config"])
            if steps is None:
                continue
            key = desktop_binding_key(mapping["gesture_id"])
            if key is not None:
                profile.bindings[key].steps = steps
                continue
            custom = profile.find_custom(mapping["gesture_id"])
            if custom is not None:
                custom.steps = steps
        return asdict(profile)

    @staticmethod
    def _ensure_owner(connection: sqlite3.Connection, user_id: str) -> None:
        if user_id == _LEGACY_USER_ID:
            connection.execute(
                """
                INSERT OR IGNORE INTO users
                    (id, email, display_name, password_salt, password_hash, password_iterations, created_at)
                VALUES (?, 'legacy-test-user@invalid.local', 'Legacy test user', '', '', 1, ?)
                """,
                (user_id, _now()),
            )

    @staticmethod
    def _require_profile(
        connection: sqlite3.Connection, profile_id: str, user_id: str
    ) -> sqlite3.Row:
        row = connection.execute(
            "SELECT * FROM profiles WHERE id = ? AND user_id = ?", (profile_id, user_id)
        ).fetchone()
        if row is None:
            raise ProfileNotFoundError(f"Profile '{profile_id}' was not found.")
        return row

    @classmethod
    def _stored(cls, connection: sqlite3.Connection, row: sqlite3.Row) -> StoredProfile:
        try:
            data = json.loads(row["settings_json"])
            gestures = connection.execute(
                "SELECT * FROM gestures WHERE profile_id = ? ORDER BY created_at, id", (row["id"],)
            ).fetchall()
            data["custom"] = [
                {
                    "id": gesture["id"],
                    "name": gesture["name"],
                    "template": json.loads(gesture["template_json"]),
                    "threshold": gesture["threshold"],
                    "enabled": bool(gesture["enabled"]),
                    "steps": [],
                    "hold_frames": gesture["hold_frames"],
                    "cooldown_s": gesture["cooldown_s"],
                    "outline": json.loads(gesture["outline_json"]),
                    "pose_id": gesture["pose_id"],
                    "sample_count": gesture["sample_count"],
                }
                for gesture in gestures
            ]
            return StoredProfile(
                row["id"], row["name"], profile_from_dict(data), row["user_id"], row["created_at"], row["updated_at"]
            )
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            raise ProfileStorageError(f"Could not load profile '{row['id']}': {exc}") from exc

    @staticmethod
    def _mapping(row: sqlite3.Row) -> dict[str, Any]:
        config = json.loads(row["action_config_json"])
        return {
            "id": row["id"],
            "gesture_id": row["gesture_id"],
            "action_type": row["action_type"],
            "action_config": config,
            "enabled": bool(row["enabled"]),
            "summary": describe_action(row["action_type"], config),
            "updated_at": row["updated_at"],
        }


def parse_export(data: Any) -> tuple[Profile, list[tuple[str, str, dict[str, Any], bool]], str]:
    """Check an exported profile. Returns (profile, mappings, name); raises ValueError naming the problem."""
    if not isinstance(data, dict) or data.get("format") != EXPORT_FORMAT:
        raise ValueError("This file is not an Owlnyx profile export.")
    if data.get("version") != EXPORT_VERSION:
        raise ValueError("This profile was exported by a newer version of Owlnyx.")
    name = data.get("name")
    if not isinstance(name, str):
        raise ValueError("The profile has no name.")
    name = _clean_name(name)
    profile = Profile()

    settings = data.get("settings", {})
    if not isinstance(settings, dict):
        raise ValueError("settings must be an object.")
    if "swipe_distance" in settings:
        profile.general.swipe_distance = _finite(settings["swipe_distance"], "Swipe distance", 0.05, 1.0)
    for flag in ("show_preview", "practice_mode"):
        if flag in settings:
            if not isinstance(settings[flag], bool):
                raise ValueError(f"{flag} must be true or false.")
            setattr(profile.general, flag, settings[flag])

    bindings = data.get("bindings", {})
    if not isinstance(bindings, dict):
        raise ValueError("bindings must be an object.")
    for key, value in bindings.items():
        if key not in BUILTINS or not isinstance(value, dict):
            continue
        binding = profile.bindings[key]
        if "enabled" in value:
            if not isinstance(value["enabled"], bool):
                raise ValueError(f"bindings.{key}.enabled must be true or false.")
            binding.enabled = value["enabled"]
        if "hold_frames" in value:
            binding.hold_frames = _whole(value["hold_frames"], f"bindings.{key}.hold_frames", 1, 120)
        if "cooldown_s" in value:
            binding.cooldown_s = _finite(value["cooldown_s"], f"bindings.{key}.cooldown_s", 0, 60)

    gestures = data.get("gestures", [])
    if not isinstance(gestures, list) or len(gestures) > MAX_GESTURES:
        raise ValueError(f"gestures must be a list of up to {MAX_GESTURES}.")
    refs: dict[str, str] = {}
    names: set[str] = set()
    for index, item in enumerate(gestures, start=1):
        if not isinstance(item, dict):
            raise ValueError(f"Gesture {index} must be an object.")
        gesture_name = item.get("name")
        if not isinstance(gesture_name, str) or not 0 < len(gesture_name.strip()) <= 64:
            raise ValueError(f"Gesture {index} needs a name of 1 to 64 characters.")
        if gesture_name.strip().casefold() in names:
            raise ValueError(f'Two gestures are called "{gesture_name.strip()}".')
        names.add(gesture_name.strip().casefold())
        template = item.get("template")
        if not isinstance(template, list) or len(template) != FEATURE_LENGTH:
            raise ValueError(f'Gesture "{gesture_name}" has an unreadable recording.')
        outline = item.get("outline", [])
        if not isinstance(outline, list) or len(outline) not in (0, 21):
            raise ValueError(f'Gesture "{gesture_name}" has an unreadable outline.')
        gesture = CustomGesture(
            id=new_custom_id(),
            name=gesture_name.strip(),
            template=[_finite(v, "Template value", -100, 100) for v in template],
            threshold=_finite(item.get("threshold"), "Threshold", 0.01, 10),
            enabled=bool(item.get("enabled", True)),
            hold_frames=_whole(item.get("hold_frames", 8), "hold_frames", 1, 120),
            cooldown_s=_finite(item.get("cooldown_s", 1.0), "cooldown_s", 0, 60),
            outline=[
                [_finite(p[0], "Outline", -1, 2), _finite(p[1], "Outline", -1, 2)]
                for p in outline
                if isinstance(p, list) and len(p) == 2
            ],
            sample_count=_whole(item.get("sample_count", 0), "sample_count", 0, 100_000),
        )
        if len(gesture.outline) != len(outline):
            raise ValueError(f'Gesture "{gesture_name}" has an unreadable outline.')
        if isinstance(item.get("ref"), str):
            refs[item["ref"]] = gesture.id
        profile.custom.append(gesture)

    raw_mappings = data.get("mappings", [])
    if not isinstance(raw_mappings, list) or len(raw_mappings) > MAX_MAPPINGS:
        raise ValueError(f"mappings must be a list of up to {MAX_MAPPINGS}.")
    known = known_gesture_ids(profile)
    mappings = []
    for index, item in enumerate(raw_mappings, start=1):
        if not isinstance(item, dict) or not isinstance(item.get("gesture"), str):
            raise ValueError(f"Mapping {index} must name its gesture.")
        gesture_id = refs.get(item["gesture"], item["gesture"])
        if gesture_id not in known:
            raise ValueError(f"Mapping {index} is for a gesture that is not in this profile.")
        config = item.get("action_config", {})
        if not isinstance(config, dict):
            raise ValueError(f"Mapping {index} has unreadable settings.")
        action_type = item.get("action_type")
        if not isinstance(action_type, str):
            raise ValueError(f"Mapping {index} has no action type.")
        mappings.append((gesture_id, action_type, normalize_action(action_type, config), bool(item.get("enabled"))))
    return profile, mappings, name
