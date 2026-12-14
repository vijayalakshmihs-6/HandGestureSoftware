import json
from copy import deepcopy
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

import keyring
import pytest

from gesture_control.auth_client import AuthError, OwlnyxAuthClient
from gesture_control.session_store import SecureSessionStore, SecureStorageError


class MemorySessionStore:
    def __init__(self):
        self.payload = {"sessions": {}, "active_email": ""}

    def load(self):
        return deepcopy(self.payload)

    def save(self, payload):
        self.payload = deepcopy(payload)


def start_server():
    requests = []
    logout_tokens = []
    users_by_token = {}
    next_token = 0

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            nonlocal next_token
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length)) if length else {}
            cookie = self.headers.get("Cookie")
            requests.append((self.path, body, cookie))
            if self.path in {"/api/auth/login", "/api/desktop/auth/register"}:
                next_token += 1
                token = f"session-{next_token}"
                user = {"id": token, "email": body["email"], "name": body["email"].split("@")[0]}
                users_by_token[token] = user
                self._send_json(200, {"user": user}, f"owlnyx_session={token}; HttpOnly; Path=/")
            elif self.path == "/api/auth/logout":
                token = self._cookie_token()
                logout_tokens.append(token)
                users_by_token.pop(token, None)
                self._send_empty(204, "owlnyx_session=; Max-Age=0; Path=/")
            else:
                self._send_json(202, {"message": "accepted"})

        def do_GET(self):
            token = self._cookie_token()
            user = users_by_token.get(token)
            if user is None:
                self._send_json(401, {"detail": "Sign in to continue."})
            else:
                self._send_json(200, {"user": user})

        def _cookie_token(self):
            cookie = self.headers.get("Cookie", "")
            return cookie.removeprefix("owlnyx_session=")

        def _send_json(self, status, payload, set_cookie=None):
            content = json.dumps(payload).encode()
            self.send_response(status)
            if set_cookie:
                self.send_header("Set-Cookie", set_cookie)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)

        def _send_empty(self, status, set_cookie=None):
            self.send_response(status)
            if set_cookie:
                self.send_header("Set-Cookie", set_cookie)
            self.send_header("Content-Length", "0")
            self.end_headers()

        def log_message(self, _format, *_args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, thread, requests, logout_tokens


def test_desktop_auth_client_reuses_session_cookie_for_logout():
    server, thread, requests, logout_tokens = start_server()
    try:
        client = OwlnyxAuthClient(f"http://127.0.0.1:{server.server_port}", MemorySessionStore())
        client.login("person@example.test", "password")
        client.logout()
    finally:
        server.shutdown()
        thread.join()
        server.server_close()

    assert requests == [
        (
            "/api/auth/login",
            {"email": "person@example.test", "password": "password"},
            None,
        ),
        ("/api/auth/logout", {}, "owlnyx_session=session-1"),
    ]
    assert logout_tokens == ["session-1"]


def test_unavailable_auth_service_suggests_restarting_the_app():
    client = OwlnyxAuthClient("http://127.0.0.1:1", MemorySessionStore())

    with pytest.raises(AuthError, match="Close and reopen Hand Gesture Control"):
        client.login("person@example.test", "password")


def test_desktop_sessions_persist_restore_switch_and_logout_per_account():
    server, thread, requests, logout_tokens = start_server()
    store = MemorySessionStore()
    try:
        client = OwlnyxAuthClient(f"http://127.0.0.1:{server.server_port}", store)
        client.login("one@example.test", "password")
        previous_email = client.begin_add_account()
        assert previous_email == "one@example.test"
        client.login("two@example.test", "password")

        restarted_client = OwlnyxAuthClient(f"http://127.0.0.1:{server.server_port}", store)
        assert restarted_client.restore_session() is True
        assert restarted_client.current_user["email"] == "two@example.test"
        restarted_client.switch_account("one@example.test")
        assert restarted_client.current_user["email"] == "one@example.test"
        restarted_client.logout()
        assert restarted_client.account_emails == ["two@example.test"]
    finally:
        server.shutdown()
        thread.join()
        server.server_close()

    assert logout_tokens == ["session-1"]
    assert store.payload["active_email"] == ""
    assert requests[-1] == ("/api/auth/logout", {}, "owlnyx_session=session-1")


def test_secure_session_store_uses_the_os_credential_vault(monkeypatch):
    stored = {}
    backend_type = type(
        "WindowsCredentialBackend", (), {"priority": 1, "__module__": "keyring.backends.Windows"}
    )
    monkeypatch.setattr(keyring, "get_keyring", lambda: backend_type())
    monkeypatch.setattr(keyring, "get_password", lambda service, username: stored.get((service, username)))
    monkeypatch.setattr(keyring, "set_password", lambda service, username, value: stored.__setitem__((service, username), value))

    session_store = SecureSessionStore()
    session_store.save({"sessions": {}, "active_email": ""})

    assert session_store.load() == {"sessions": {}, "active_email": ""}
    assert all("token" not in str(key).casefold() for key in stored)


def test_secure_session_store_refuses_an_insecure_backend(monkeypatch):
    backend_type = type(
        "InsecureCredentialBackend", (), {"priority": 0, "__module__": "keyring.backends.Windows"}
    )
    monkeypatch.setattr(keyring, "get_keyring", lambda: backend_type())
    with pytest.raises(SecureStorageError):
        SecureSessionStore()
