import pytest
from fastapi.testclient import TestClient

from backend.app import create_app
from backend.ratelimit import RateLimited, SlidingWindowLimiter
from backend.settings import BackendSettings
from tests.backend_helpers import PASSWORD, register

NEW_PASSWORD = "a different long passphrase"


def login(client: TestClient, email: str, password: str = PASSWORD):
    return client.post("/api/auth/login", json={"email": email, "password": password})


def test_repeated_wrong_passwords_are_rate_limited_per_email(tmp_path):
    app = create_app(profile_directory=tmp_path)
    with TestClient(app) as client:
        register(client, "target@example.test")
        client.post("/api/auth/logout")
        for _ in range(8):
            assert login(client, "target@example.test", "wrong password").status_code == 401
        blocked = login(client, "target@example.test")
        assert blocked.status_code == 429
        assert int(blocked.headers["retry-after"]) > 0
        assert "Too many attempts" in blocked.json()["detail"]
        # Another account is not locked out by someone guessing this one.
        register(client, "bystander@example.test")


def test_a_successful_sign_in_clears_earlier_failures(tmp_path):
    app = create_app(profile_directory=tmp_path)
    with TestClient(app) as client:
        register(client, "person@example.test")
        for _ in range(7):
            login(client, "person@example.test", "wrong password")
        assert login(client, "person@example.test").status_code == 200
        for _ in range(7):
            assert login(client, "person@example.test", "wrong password").status_code == 401


def test_sliding_window_forgets_old_attempts():
    now = [0.0]
    limiter = SlidingWindowLimiter(2, 60, clock=lambda: now[0])
    limiter.hit("key")
    limiter.hit("key")
    with pytest.raises(RateLimited):
        limiter.check("key")
    now[0] = 61
    limiter.check("key")


def test_account_name_and_password_changes(tmp_path):
    app = create_app(profile_directory=tmp_path)
    with TestClient(app) as laptop, TestClient(app) as phone:
        register(laptop, "me@example.test", "Me")
        assert login(phone, "me@example.test").status_code == 200

        renamed = laptop.patch("/api/auth/me", json={"name": "  New name  "})
        assert renamed.json()["user"]["name"] == "New name"

        sessions = laptop.get("/api/auth/sessions").json()
        assert len(sessions) == 2
        assert sum(item["current"] for item in sessions) == 1
        assert all(item["user_agent"] for item in sessions)

        wrong = laptop.post("/api/auth/password", json={"current_password": "nope", "new_password": NEW_PASSWORD})
        assert wrong.status_code == 403
        same = laptop.post("/api/auth/password", json={"current_password": PASSWORD, "new_password": PASSWORD})
        assert same.status_code == 422
        changed = laptop.post("/api/auth/password", json={"current_password": PASSWORD, "new_password": NEW_PASSWORD})
        assert changed.json() == {"signed_out_sessions": 1}

        assert phone.get("/api/auth/me").status_code == 401
        assert laptop.get("/api/auth/me").status_code == 200
        laptop.post("/api/auth/logout")
        assert login(laptop, "me@example.test").status_code == 401
        assert login(laptop, "me@example.test", NEW_PASSWORD).status_code == 200


def test_signing_out_other_devices(tmp_path):
    app = create_app(profile_directory=tmp_path)
    with TestClient(app) as first, TestClient(app) as second, TestClient(app) as third:
        register(first, "me@example.test")
        login(second, "me@example.test")
        login(third, "me@example.test")
        sessions = first.get("/api/auth/sessions").json()
        current = next(item for item in sessions if item["current"])
        other = next(item for item in sessions if not item["current"])

        assert first.delete(f"/api/auth/sessions/{current['id']}").status_code == 409
        assert first.delete("/api/auth/sessions/missing").status_code == 404
        assert first.delete(f"/api/auth/sessions/{other['id']}").status_code == 204
        assert len(first.get("/api/auth/sessions").json()) == 2

        assert first.post("/api/auth/sessions/revoke-others").json() == {"signed_out_sessions": 1}
        assert second.get("/api/auth/me").status_code == 401
        assert third.get("/api/auth/me").status_code == 401
        assert first.get("/api/auth/me").status_code == 200


def test_deleting_an_account_removes_its_data(tmp_path):
    app = create_app(profile_directory=tmp_path)
    with TestClient(app) as client:
        user = register(client, "leaving@example.test")
        client.post("/api/profiles", json={"name": "Work"})
        assert client.request("DELETE", "/api/auth/me", json={"password": "wrong"}).status_code == 403
        assert client.request("DELETE", "/api/auth/me", json={"password": PASSWORD}).status_code == 204
        assert client.get("/api/auth/me").status_code == 401
        assert login(client, "leaving@example.test").status_code == 401
        assert app.state.profile_store.list(user["id"]) == []
        # The email can be used again.
        register(client, "leaving@example.test")


def test_cookie_settings_are_checked(monkeypatch):
    monkeypatch.setenv("OWLNYX_COOKIE_SAMESITE", "none")
    with pytest.raises(RuntimeError, match="SECURE"):
        BackendSettings.from_environment()
    monkeypatch.setenv("OWLNYX_COOKIE_SECURE", "true")
    settings = BackendSettings.from_environment()
    assert settings.cookie_samesite == "none" and settings.cookie_secure


def test_new_environment_prefix_wins_over_the_old_spelling(monkeypatch, tmp_path):
    monkeypatch.setenv("OWNLYNX_CORS_ORIGINS", "http://old.example")
    assert BackendSettings.from_environment().allowed_origins == ("http://old.example",)
    monkeypatch.setenv("OWLNYX_CORS_ORIGINS", "http://new.example/, http://second.example")
    assert BackendSettings.from_environment().allowed_origins == ("http://new.example", "http://second.example")


def test_requests_from_other_sites_are_refused(tmp_path):
    app = create_app(profile_directory=tmp_path)
    with TestClient(app) as client:
        register(client)
        refused = client.post("/api/profiles", json={"name": "X"}, headers={"Origin": "https://evil.example"})
        assert refused.status_code == 403
        allowed = client.post("/api/profiles", json={"name": "X"}, headers={"Origin": "http://localhost:5173"})
        assert allowed.status_code == 201
        assert allowed.headers["x-content-type-options"] == "nosniff"
        assert allowed.headers["cache-control"] == "no-store"
