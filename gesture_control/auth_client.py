"""HTTP client for desktop sign-in to the Owlnyx account service."""

from __future__ import annotations

import json
from http.cookies import SimpleCookie
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from gesture_control.session_store import SecureSessionStore, SecureStorageError

DEFAULT_API_URL = "http://127.0.0.1:8000"


class AuthError(RuntimeError):
    """A sign-in request could not be completed."""

    def __init__(self, message: str, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


class OwlnyxAuthClient:
    def __init__(self, base_url: str = DEFAULT_API_URL, session_store=None) -> None:
        self.base_url = base_url.rstrip("/")
        self._session_store = session_store if session_store is not None else SecureSessionStore()
        stored = self._session_store.load()
        self._accounts: dict[str, dict[str, str]] = stored["sessions"]
        self.active_email = str(stored.get("active_email", ""))
        active = self._accounts.get(self.active_email, {})
        self._session_token = active.get("token")
        self.current_user: dict[str, str] | None = (
            {"email": self.active_email, "name": active.get("name", "")} if self._session_token else None
        )

    def login(self, email: str, password: str) -> None:
        payload = self._request("/api/auth/login", {"email": email, "password": password})
        self._activate_user(payload["user"])

    def register(self, name: str, email: str, password: str) -> None:
        payload = self._request(
            "/api/desktop/auth/register",
            {"name": name, "email": email, "password": password},
        )
        self._activate_user(payload["user"])

    def restore_session(self) -> bool:
        if not self._session_token:
            return False
        try:
            payload = self._request("/api/auth/me", method="GET")
        except AuthError as exc:
            if exc.status_code != 401:
                raise
            self._remove_active_account()
            return False
        self._activate_user(payload["user"])
        return True

    @property
    def account_emails(self) -> list[str]:
        return sorted(self._accounts, key=str.casefold)

    def begin_add_account(self) -> str:
        previous_email = self.active_email
        self.active_email = ""
        self.current_user = None
        self._session_token = None
        return previous_email

    def switch_account(self, email: str) -> None:
        account = self._accounts.get(email)
        if account is None:
            raise AuthError("That account is not saved on this computer.")
        previous_email = self.active_email
        previous_token = self._session_token
        previous_user = self.current_user
        self.active_email = email
        self._session_token = account["token"]
        try:
            payload = self._request("/api/auth/me", method="GET")
        except AuthError as exc:
            if exc.status_code == 401:
                self._accounts.pop(email, None)
                self.active_email = previous_email if previous_email in self._accounts else ""
                self._session_token = self._accounts.get(self.active_email, {}).get("token")
                self.current_user = previous_user if self.active_email else None
                self._save_sessions()
            else:
                self.active_email = previous_email
                self._session_token = previous_token
                self.current_user = previous_user
            raise
        self._activate_user(payload["user"])

    def logout(self) -> None:
        try:
            if self._session_token:
                self._request("/api/auth/logout", {})
        finally:
            self._remove_active_account()

    def _activate_user(self, user: dict[str, str]) -> None:
        email = user["email"]
        if not self._session_token:
            raise AuthError("The backend did not issue a desktop session.")
        self.active_email = email
        self.current_user = {"email": email, "name": user["name"]}
        self._accounts[email] = {"token": self._session_token, "name": user["name"]}
        self._save_sessions()

    def _remove_active_account(self) -> None:
        active_email = self.active_email
        if active_email:
            self._accounts.pop(active_email, None)
        self.active_email = ""
        self.current_user = None
        self._session_token = None
        self._save_sessions()

    def _save_sessions(self) -> None:
        try:
            self._session_store.save({"sessions": self._accounts, "active_email": self.active_email})
        except SecureStorageError as exc:
            raise AuthError(str(exc)) from exc

    def _request(
        self, path: str, body: dict[str, str] | None = None, timeout: float = 5, method: str = "POST"
    ) -> dict:
        headers = {
            "Content-Type": "application/json",
            "User-Agent": "HandGestureControl-Desktop",
        }
        if self._session_token:
            headers["Cookie"] = f"owlnyx_session={self._session_token}"
        request = Request(
            f"{self.base_url}{path}",
            data=json.dumps(body).encode("utf-8") if body is not None else None,
            headers=headers,
            method=method,
        )
        try:
            with urlopen(request, timeout=timeout) as response:
                return self._response_payload(response)
        except HTTPError as exc:
            try:
                payload = json.loads(exc.read())
            except (json.JSONDecodeError, UnicodeDecodeError):
                detail = f"Sign-in failed (HTTP {exc.code})."
            else:
                fallback = f"Sign-in failed (HTTP {exc.code})."
                detail = payload.get("detail", fallback) if isinstance(payload, dict) else fallback
                if isinstance(detail, list) and detail and isinstance(detail[0], dict):
                    detail = detail[0].get("msg", fallback)
            raise AuthError(str(detail), exc.code) from exc
        except (URLError, TimeoutError) as exc:
            raise AuthError(
                f"Can't reach the local Owlnyx service at {self.base_url}. "
                "Close and reopen Hand Gesture Control, then try again."
            ) from exc

    def _response_payload(self, response) -> dict:
        set_cookie = response.headers.get("Set-Cookie")
        if set_cookie:
            cookie = SimpleCookie()
            cookie.load(set_cookie)
            session = cookie.get("owlnyx_session")
            if session is not None:
                self._session_token = session.value or None
        content = response.read()
        return json.loads(content) if content else {}
