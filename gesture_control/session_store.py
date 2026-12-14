"""Use the operating system credential vault for desktop session tokens."""

from __future__ import annotations

import json
import sys
from typing import Any

import keyring
from keyring.errors import KeyringError, NoKeyringError

_SERVICE = "Owlnyx Hand Gesture Control"
_USERNAME = "desktop-sessions"
_SECURE_BACKENDS = {
    "win32": {"keyring.backends.Windows"},
    "darwin": {"keyring.backends.macOS"},
    "linux": {"keyring.backends.SecretService", "keyring.backends.kwallet", "keyring.backends.libsecret"},
}


class SecureStorageError(RuntimeError):
    """Raised when the OS credential vault is unavailable or cannot be used."""


class SecureSessionStore:
    def __init__(self) -> None:
        try:
            self.backend = keyring.get_keyring()
            secure_modules = _SECURE_BACKENDS.get(sys.platform, set())
            backend_module = type(self.backend).__module__
            if backend_module == "keyring.backends.chainer":
                chained_backends = self.backend.backends
                secure_backend = bool(chained_backends) and all(
                    type(backend).__module__ in secure_modules for backend in chained_backends
                )
            else:
                secure_backend = backend_module in secure_modules
            if self.backend.priority <= 0 or not secure_backend:
                raise SecureStorageError("No secure operating-system credential store is available.")
        except (KeyringError, NoKeyringError, RuntimeError) as exc:
            if isinstance(exc, SecureStorageError):
                raise
            raise SecureStorageError("Could not access the operating-system credential store.") from exc

    def load(self) -> dict[str, Any]:
        try:
            payload = keyring.get_password(_SERVICE, _USERNAME)
        except (KeyringError, RuntimeError) as exc:
            raise SecureStorageError("Could not read saved desktop sessions from the credential store.") from exc
        if payload is None:
            return {"sessions": {}, "active_email": ""}
        try:
            stored = json.loads(payload)
        except json.JSONDecodeError as exc:
            raise SecureStorageError("Saved desktop sessions could not be decoded.") from exc
        if not isinstance(stored, dict) or not isinstance(stored.get("sessions"), dict):
            raise SecureStorageError("Saved desktop sessions have an invalid format.")
        return stored

    def save(self, payload: dict[str, Any]) -> None:
        try:
            keyring.set_password(_SERVICE, _USERNAME, json.dumps(payload))
        except (KeyringError, RuntimeError) as exc:
            raise SecureStorageError("Could not save desktop sessions to the credential store.") from exc
