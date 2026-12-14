"""Environment configuration for the Owlnyx backend.

Variables are read with the ``OWLNYX_`` prefix. Earlier releases spelled it ``OWNLYNX_``; that spelling
still works so existing setups keep running, but the new one wins when both are set.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

PREFIXES = ("OWLNYX_", "OWNLYNX_")
LOCAL_FRONTEND_ORIGINS = (
    "http://localhost:3000",
    "http://localhost:5173",
    "http://localhost:4173",
    "http://127.0.0.1:3000",
    "http://127.0.0.1:5173",
    "http://127.0.0.1:4173",
)
_TRUE = {"1", "true", "yes", "on"}


def env(name: str, default: str | None = None) -> str | None:
    for prefix in PREFIXES:
        value = os.environ.get(prefix + name)
        if value is not None:
            return value
    return default


def env_flag(name: str, default: bool = False) -> bool:
    value = env(name)
    return default if value is None else value.strip().casefold() in _TRUE


def env_int(name: str, default: int, minimum: int, maximum: int) -> int:
    value = env(name)
    try:
        number = int(value) if value is not None else default
    except ValueError as exc:
        raise RuntimeError(f"OWLNYX_{name} must be a whole number.") from exc
    return min(max(number, minimum), maximum)


@dataclass(frozen=True)
class BackendSettings:
    allowed_origins: tuple[str, ...]
    cookie_secure: bool
    cookie_samesite: str
    demo_camera_default: bool
    history_days: int

    @classmethod
    def from_environment(cls) -> BackendSettings:
        configured = env("CORS_ORIGINS")
        origins = (
            tuple(origin.strip().rstrip("/") for origin in configured.split(",") if origin.strip())
            if configured
            else LOCAL_FRONTEND_ORIGINS
        )
        same_site = (env("COOKIE_SAMESITE", "lax") or "lax").strip().casefold()
        if same_site not in {"lax", "strict", "none"}:
            raise RuntimeError("OWLNYX_COOKIE_SAMESITE must be lax, strict, or none.")
        secure = env_flag("COOKIE_SECURE")
        if same_site == "none" and not secure:
            # Browsers reject SameSite=None cookies that are not Secure, which would silently break sign-in.
            raise RuntimeError("OWLNYX_COOKIE_SAMESITE=none also needs OWLNYX_COOKIE_SECURE=true.")
        return cls(
            allowed_origins=origins,
            cookie_secure=secure,
            cookie_samesite=same_site,
            demo_camera_default=env_flag("DEMO_CAMERA"),
            history_days=env_int("HISTORY_DAYS", 90, 1, 3650),
        )
