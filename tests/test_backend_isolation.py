"""Every private route needs a signed-in user, and one user can never reach another user's data."""

from __future__ import annotations

import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from backend.app import create_app
from backend.routes import auth, history, profiles, recognition
from tests.backend_helpers import DEMO_GESTURES, DemoRun, register
from tests.test_backend_enrollment import open_palm_sample

# Routes that are meant to work without an account. Logout is safe to call signed out: it just clears the cookie.
PUBLIC_ROUTES = {
    ("GET", "/api/health"),
    ("POST", "/api/auth/register"),
    ("POST", "/api/auth/login"),
    ("POST", "/api/auth/logout"),
}


def test_every_private_route_refuses_a_signed_out_request(tmp_path):
    app = create_app(database_path=tmp_path / "owlnyx.sqlite3")
    # FastAPI wraps included routers, so the routes are read from the router modules the app includes.
    private = [
        (method, route.path)
        for module in (auth, history, profiles, recognition)
        for route in module.router.routes
        if isinstance(route, APIRoute) and route.path.startswith("/api")
        for method in route.methods - {"HEAD", "OPTIONS"}
        if (method, route.path) not in PUBLIC_ROUTES
    ]
    assert len(private) > 25, "the sweep should be covering the whole API"
    with TestClient(app) as client:
        for method, path in private:
            url = path.replace("{profile_id}", "x").replace("{gesture_id}", "x").replace("{session_id}", "x")
            response = client.request(method, url)
            assert response.status_code == 401, f"{method} {path} answered {response.status_code} without a sign-in"


def test_a_session_that_was_signed_out_stops_working(tmp_path):
    app = create_app(database_path=tmp_path / "owlnyx.sqlite3")
    with TestClient(app) as client:
        register(client)
        stolen_cookie = client.cookies.get("owlnyx_session")
        assert client.get("/api/profiles").status_code == 200
        assert client.post("/api/auth/logout").status_code == 204
        client.cookies.set("owlnyx_session", stolen_cookie)
        assert client.get("/api/profiles").status_code == 401


def test_one_user_cannot_read_or_change_another_users_gestures(tmp_path):
    app = create_app(database_path=tmp_path / "owlnyx.sqlite3")
    sample = open_palm_sample()
    with TestClient(app) as owner, TestClient(app) as intruder:
        register(owner, "owner@example.test", "Owner")
        register(intruder, "intruder@example.test", "Intruder")
        profile_id = owner.post("/api/profiles", json={"name": "Private"}).json()["id"]
        # A built-in gesture already uses the open palm, so switch the built-ins off to record this pose.
        user_id = owner.get("/api/auth/me").json()["user"]["id"]
        private = app.state.profile_store.get(profile_id, user_id)
        for binding in private.profile.bindings.values():
            binding.enabled = False
        app.state.profile_store.save(private, user_id)
        enrolled = owner.post(
            f"/api/profiles/{profile_id}/gestures/enroll", json={"name": "Secret pose", "samples": [sample] * 20}
        )
        assert enrolled.status_code == 201, enrolled.text
        gesture_id = enrolled.json()["id"]
        assert owner.put(
            f"/api/profiles/{profile_id}/mappings/{gesture_id}",
            json={"action_type": "open_url", "action_config": {"url": "https://example.test"}, "enabled": True},
        ).status_code == 200

        base = f"/api/profiles/{profile_id}"
        attempts = [
            ("GET", base, None),
            ("PATCH", base, {"name": "Taken over"}),
            ("DELETE", base, None),
            ("POST", f"{base}/activate", None),
            ("POST", f"{base}/duplicate", {}),
            ("GET", f"{base}/export", None),
            ("GET", f"{base}/export/desktop", None),
            ("GET", f"{base}/gestures", None),
            ("POST", f"{base}/gestures/enroll", {"name": "Planted", "samples": [sample] * 20}),
            ("PATCH", f"{base}/gestures/{gesture_id}", {"name": "Renamed"}),
            ("DELETE", f"{base}/gestures/{gesture_id}", None),
            ("GET", f"{base}/mappings", None),
            (
                "PUT",
                f"{base}/mappings/{gesture_id}",
                {"action_type": "open_url", "action_config": {"url": "https://evil.test"}, "enabled": True},
            ),
            ("DELETE", f"{base}/mappings/{gesture_id}", None),
            ("GET", f"{base}/settings", None),
            ("PATCH", f"{base}/settings", {"practice_mode": True}),
        ]
        for method, path, body in attempts:
            response = intruder.request(method, path, json=body) if body is not None else intruder.request(method, path)
            assert response.status_code == 404, f"{method} {path} answered {response.status_code} for another user"

        # The intruder's own lists never mention the owner's data, and nothing of the owner's was altered.
        assert profile_id not in {profile["id"] for profile in intruder.get("/api/profiles").json()}
        assert gesture_id not in {gesture["id"] for gesture in intruder.get("/api/gestures").json()}
        untouched = owner.get(base).json()
        assert untouched["name"] == "Private"
        assert any(gesture["id"] == gesture_id and gesture["name"] == "Secret pose" for gesture in untouched["gestures"])
        mappings = owner.get(f"{base}/mappings").json()
        assert [item["action_config"]["url"] for item in mappings] == ["https://example.test"]


def test_performance_data_is_only_visible_to_the_user_who_produced_it(tmp_path):
    run = DemoRun()
    app = create_app(
        profile_directory=tmp_path, detector_factory=run.detector_factory, camera_factory=run.camera_factory
    )
    with TestClient(app) as owner, TestClient(app) as other:
        register(owner, "owner@example.test", "Owner")
        register(other, "other@example.test", "Other")
        owner.post("/api/recognition/start")
        assert run.camera.finished.wait(20)
        owner.post("/api/recognition/stop")
        assert len(owner.get("/api/activity").json()) == len(DEMO_GESTURES)
        assert owner.get("/api/stats/summary").json()["gestures"] == len(DEMO_GESTURES)
        assert other.get("/api/activity").json() == []
        assert other.get("/api/recognition/sessions").json() == []
        assert other.get("/api/stats/summary").json()["gestures"] == 0
        # Clearing someone else's history is not possible either: it only ever clears the caller's own.
        other.delete("/api/activity")
        assert len(owner.get("/api/activity").json()) == len(DEMO_GESTURES)


@pytest.mark.parametrize("password", ["short", "x" * 129])
def test_registration_refuses_passwords_outside_the_allowed_length(tmp_path, password):
    app = create_app(database_path=tmp_path / "owlnyx.sqlite3")
    with TestClient(app) as client:
        response = client.post(
            "/api/auth/register", json={"name": "Person", "email": "person@example.test", "password": password}
        )
        assert response.status_code == 422
        assert client.get("/api/auth/me").status_code == 401


def test_passwords_are_stored_only_as_salted_hashes(tmp_path):
    database_path = tmp_path / "owlnyx.sqlite3"
    app = create_app(database_path=database_path)
    with TestClient(app) as one, TestClient(app) as two:
        register(one, "one@example.test", "One")
        register(two, "two@example.test", "Two")
    with app.state.database.connection() as connection:
        rows = connection.execute("SELECT * FROM users WHERE email LIKE '%@example.test'").fetchall()
    assert len(rows) == 2
    for row in rows:
        assert "correct horse battery" not in " ".join(str(value) for value in tuple(row))
        assert len(row["password_hash"]) == 64 and len(row["password_salt"]) == 32
    # Same password, different salt: the stored values differ.
    assert rows[0]["password_hash"] != rows[1]["password_hash"]
    assert rows[0]["password_salt"] != rows[1]["password_salt"]
