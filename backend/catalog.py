"""The gestures the web app knows about: built-in recognizer labels, ready-made poses, swipes and your own."""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Any

from gesture_control.custom_gestures import READY_POSES
from gesture_control.profile import POSE_BUILTINS, Profile, default_bindings
from gesture_control.steps import describe_steps

DEMO_POSES_PATH = Path(__file__).parent / "data" / "demo_poses.json"
BUILTIN = "builtin"
BUILTIN_POSE = "builtin_pose"
BUILTIN_MOTION = "builtin_motion"
CUSTOM = "custom"


@dataclass(frozen=True)
class CatalogEntry:
    id: str
    name: str
    kind: str
    description: str
    bindings: tuple[str, ...]  # Desktop binding keys this entry switches on and off.
    outline_pose: str | None = None
    desktop_note: str = ""


_ENTRIES = (
    CatalogEntry(
        "OPEN_PALM", "Open palm", BUILTIN, "All five fingers spread, palm towards the camera.",
        ("swipe_right", "swipe_left"), "OPEN_PALM", "Finishes air mouse and volume modes. Needed for swipes.",
    ),
    CatalogEntry("FIST", "Fist", BUILTIN, "Close all fingers, with the thumb tucked in.", ("fist",), "FIST"),
    CatalogEntry(
        "PEACE", "Peace sign", BUILTIN, "Raise your index and middle fingers.", ("peace", "peace_left"), "PEACE"
    ),
    CatalogEntry(
        "POINTER", "Pointer", BUILTIN, "Point with your index finger, other fingers curled.",
        ("pointer_mode",), "POINTER", "Starts air mouse mode.",
    ),
    CatalogEntry(
        "PINCH", "Pinch", BUILTIN, "Thumb touching index finger, other three fingers up, like an OK sign.",
        ("volume_mode",), None, "Starts volume mode.",
    ),
    CatalogEntry(
        "SWIPE_RIGHT", "Swipe right", BUILTIN_MOTION, "Move an open hand quickly to the right.",
        ("swipe_right",), "OPEN_PALM",
    ),
    CatalogEntry(
        "SWIPE_LEFT", "Swipe left", BUILTIN_MOTION, "Move an open hand quickly to the left.",
        ("swipe_left",), "OPEN_PALM",
    ),
    *(
        CatalogEntry(
            f"pose:{pose}", READY_POSES[pose].name, BUILTIN_POSE, READY_POSES[pose].how + ".", (key,), pose
        )
        for key, pose in POSE_BUILTINS.items()
    ),
)
ENTRIES = {entry.id: entry for entry in _ENTRIES}
# Recognizer labels that are a resting or transitional pose, not something a person does on purpose.
UNLOGGED_LABELS = frozenset({"OPEN_PALM"})


@cache
def demo_poses() -> dict[str, dict[str, Any]]:
    return json.loads(DEMO_POSES_PATH.read_text(encoding="utf-8"))["poses"]


@cache
def _desktop_defaults() -> dict[str, str]:
    bindings = default_bindings()
    notes = {}
    for entry in _ENTRIES:
        steps = [step for key in entry.bindings[:1] for step in bindings[key].steps]
        notes[entry.id] = entry.desktop_note or (describe_steps(steps) if steps else "")
    return notes


def entry_enabled(entry: CatalogEntry, profile: Profile) -> bool:
    return any(profile.bindings[key].enabled for key in entry.bindings)


def gesture_rows(profile: Profile) -> list[dict[str, Any]]:
    poses = demo_poses()
    defaults = _desktop_defaults()
    rows: list[dict[str, Any]] = [
        {
            "id": entry.id,
            "name": entry.name,
            "kind": entry.kind,
            "enabled": entry_enabled(entry, profile),
            "description": entry.description,
            "desktop_default": defaults[entry.id],
            "outline": poses[entry.outline_pose]["outline"] if entry.outline_pose in poses else [],
        }
        for entry in _ENTRIES
    ]
    rows.extend(
        {
            "id": gesture.id,
            "name": gesture.name,
            "kind": CUSTOM,
            "enabled": gesture.enabled,
            "description": READY_POSES[gesture.pose_id].how + "." if gesture.pose_id in READY_POSES else "Your own pose.",
            "desktop_default": "",
            "outline": gesture.outline,
            "sample_count": gesture.sample_count,
        }
        for gesture in profile.custom
    )
    return rows


def known_gesture_ids(profile: Profile) -> set[str]:
    return set(ENTRIES) | {gesture.id for gesture in profile.custom}


def set_builtin_enabled(profile: Profile, gesture_id: str, enabled: bool) -> bool:
    """Switch a built-in entry on or off. Returns False if the id is not a built-in."""
    entry = ENTRIES.get(gesture_id)
    if entry is None:
        return False
    for key in entry.bindings:
        profile.bindings[key].enabled = enabled
    return True


def label_info(label: str, profile: Profile) -> tuple[str, str]:
    """The display name and kind of a recognizer or custom label."""
    entry = ENTRIES.get(label)
    if entry is not None:
        return entry.name, entry.kind
    custom = profile.find_custom(label)
    if custom is not None:
        return custom.name, CUSTOM
    return label.replace("_", " ").capitalize(), CUSTOM
