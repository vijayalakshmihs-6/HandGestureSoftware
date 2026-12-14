from fastapi.testclient import TestClient

from backend.app import create_app

PASSWORD = "correct horse battery"


def register(client: TestClient, email: str, name: str) -> dict:
    response = client.post(
        "/api/auth/register",
        json={"name": name, "email": email, "password": PASSWORD},
    )
    assert response.status_code == 201, response.text
    return response.json()["user"]


def test_registration_login_logout_and_protected_routes(tmp_path):
    app = create_app(database_path=tmp_path / "accounts.sqlite3")
    with TestClient(app) as client:
        assert client.get("/api/auth/me").status_code == 401
        registration = client.post(
            "/api/auth/register",
            json={"name": "Person", "email": "person@example.test", "password": PASSWORD},
        )
        assert registration.status_code == 201
        assert "httponly" in registration.headers["set-cookie"].lower()
        user = registration.json()["user"]
        assert user["email"] == "person@example.test"
        assert client.get("/api/auth/me").json()["user"]["id"] == user["id"]
        assert client.post(
            "/api/auth/register",
            json={"name": "Duplicate", "email": "PERSON@example.test", "password": PASSWORD},
        ).status_code == 409
        assert client.post(
            "/api/auth/login",
            json={"email": "person@example.test", "password": "not the password"},
        ).status_code == 401
        assert client.post("/api/auth/logout").status_code == 204
        assert client.get("/api/auth/me").status_code == 401
        assert client.post(
            "/api/auth/login",
            json={"email": "PERSON@example.test", "password": PASSWORD},
        ).status_code == 200
        assert client.get("/api/auth/me").status_code == 200


def test_user_profiles_mappings_and_settings_persist_without_cross_access(tmp_path):
    database_path = tmp_path / "accounts.sqlite3"
    first_app = create_app(database_path=database_path)
    second_app = create_app(database_path=database_path)
    with TestClient(first_app) as first, TestClient(second_app) as second:
        first_user = register(first, "one@example.test", "One")
        second_user = register(second, "two@example.test", "Two")
        first_profile = first.get("/api/profiles").json()[0]
        second_profile = second.get("/api/profiles").json()[0]
        assert first_profile["id"] != second_profile["id"]

        created = first.post("/api/profiles", json={"name": "Work"}).json()
        profile_id = created["id"]
        mapping_response = first.put(
            f"/api/profiles/{profile_id}/mappings/FIST",
            json={
                "action_type": "open_url",
                "action_config": {"url": "https://example.test"},
                "enabled": True,
            },
        )
        assert mapping_response.status_code == 200
        assert mapping_response.json()["enabled"] is True
        assert first.patch(
            f"/api/profiles/{profile_id}/settings",
            json={"swipe_distance": 0.4, "practice_mode": True},
        ).status_code == 200

        assert second.get(f"/api/profiles/{profile_id}").status_code == 404
        assert second.get(f"/api/profiles/{profile_id}/mappings").status_code == 404
        assert second.put(
            f"/api/profiles/{profile_id}/mappings/FIST",
            json={"action_type": "keyboard", "action_config": {}, "enabled": True},
        ).status_code == 404
        assert first.get("/api/auth/me").json()["user"]["id"] == first_user["id"]
        assert second.get("/api/auth/me").json()["user"]["id"] == second_user["id"]

    restarted_app = create_app(database_path=database_path)
    with TestClient(restarted_app) as restarted:
        assert restarted.post(
            "/api/auth/login",
            json={"email": "one@example.test", "password": PASSWORD},
        ).status_code == 200
        profiles = restarted.get("/api/profiles").json()
        work = next(profile for profile in profiles if profile["name"] == "Work")
        assert work["id"] == profile_id
        assert restarted.get(f"/api/profiles/{profile_id}/mappings").json()[0]["action_type"] == "open_url"
        settings = restarted.get(f"/api/profiles/{profile_id}/settings").json()
        assert settings["swipe_distance"] == 0.4
        assert settings["practice_mode"] is True
