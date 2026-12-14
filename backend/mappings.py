"""Action mappings: what a gesture should do, checked and normalised before it is stored.

The backend never runs these. They use the same vocabulary as the desktop app's steps, so a profile can be
downloaded in the desktop app's settings format and run there, where every step still checks its permission.
"""

from __future__ import annotations

from typing import Any
from urllib.parse import urlparse

from gesture_control.steps import APP, HOTKEY, SYSTEM, SYSTEM_ACTIONS, TEXT, URL, Step, parse_chord

MAX_TEXT = 1000
MAX_PATH = 1024
MAX_URL = 2048

# action type -> (label, the config field it needs)
ACTION_TYPES: dict[str, tuple[str, str | None]] = {
    "none": ("Do nothing", None),
    "system": ("Built-in action", "action"),
    "media": ("Media control", "action"),  # Earlier name for media built-in actions; kept for stored mappings.
    "keyboard_shortcut": ("Press a shortcut", "keys"),
    "launch_app": ("Open an app", "path"),
    "open_url": ("Open a website", "url"),
    "type_text": ("Type text", "text"),
    "custom": ("Custom data", None),
}
MEDIA_ACTIONS = ("play_pause", "mute", "media_next", "media_previous", "volume_up", "volume_down")
# The desktop modes and the neutral pose have fixed jobs there, so they cannot be given steps.
_DESKTOP_KEYS = {
    "FIST": "fist",
    "PEACE": "peace",
    "SWIPE_RIGHT": "swipe_right",
    "SWIPE_LEFT": "swipe_left",
    "pose:thumbs_up": "open_app",
    "pose:thumbs_down": "open_website",
}


def _text(config: dict[str, Any], field: str) -> str:
    value = config.get(field, "")
    if not isinstance(value, str):
        raise ValueError(f"'{field}' must be text.")
    return value


def normalize_action(action_type: str, config: dict[str, Any]) -> dict[str, Any]:
    """Return the config to store. Raises ValueError with a message for the person editing it."""
    action_type = action_type.strip()
    if action_type not in ACTION_TYPES:
        choices = ", ".join(sorted(ACTION_TYPES))
        raise ValueError(f"Unknown action type '{action_type}'. Choose one of: {choices}.")
    if action_type == "custom":
        return config
    if action_type == "none":
        return {}
    if action_type in ("system", "media"):
        action = _text(config, "action").strip()
        allowed = MEDIA_ACTIONS if action_type == "media" else tuple(SYSTEM_ACTIONS)
        if action not in allowed:
            raise ValueError("Choose a built-in action from the list.")
        return {"action": action}
    if action_type == "keyboard_shortcut":
        keys = parse_chord(_text(config, "keys"))
        return {"keys": "+".join(keys)}
    if action_type == "launch_app":
        path = _text(config, "path").strip()
        if not path:
            raise ValueError("Enter the app to open, such as notepad.exe or a full path.")
        if len(path) > MAX_PATH:
            raise ValueError(f"The app path cannot be longer than {MAX_PATH} characters.")
        return {"path": path}
    if action_type == "open_url":
        url = _text(config, "url").strip()
        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise ValueError("Enter a full web address, starting with https://")
        if len(url) > MAX_URL:
            raise ValueError(f"The web address cannot be longer than {MAX_URL} characters.")
        return {"url": url}
    text = _text(config, "text")
    if not text:
        raise ValueError("Enter the text to type.")
    if len(text) > MAX_TEXT:
        raise ValueError(f"The text cannot be longer than {MAX_TEXT} characters.")
    return {"text": text}


def describe_action(action_type: str, config: dict[str, Any]) -> str:
    """A short summary. Typed text is not repeated, as it may be private."""
    if action_type in ("system", "media"):
        return SYSTEM_ACTIONS.get(str(config.get("action", "")), "Built-in action")
    if action_type == "keyboard_shortcut":
        return "Press " + "+".join(part.capitalize() for part in str(config.get("keys", "")).split("+"))
    if action_type == "launch_app":
        return "Open " + str(config.get("path", "")).replace("\\", "/").rsplit("/", 1)[-1]
    if action_type == "open_url":
        return "Open " + (urlparse(str(config.get("url", ""))).netloc or "website")
    if action_type == "type_text":
        return "Type text"
    return ACTION_TYPES.get(action_type, ("Custom data", None))[0]


def to_steps(action_type: str, config: dict[str, Any]) -> list[Step] | None:
    """The desktop steps for a mapping, or None if it has no desktop equivalent."""
    if action_type in ("system", "media"):
        return [Step(SYSTEM, str(config["action"]))]
    if action_type == "keyboard_shortcut":
        return [Step(HOTKEY, str(config["keys"]))]
    if action_type == "launch_app":
        return [Step(APP, str(config["path"]))]
    if action_type == "open_url":
        return [Step(URL, str(config["url"]))]
    if action_type == "type_text":
        return [Step(TEXT, str(config["text"]))]
    if action_type == "none":
        return []
    return None


def desktop_binding_key(gesture_id: str) -> str | None:
    return _DESKTOP_KEYS.get(gesture_id)
