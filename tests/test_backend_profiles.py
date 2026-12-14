from fastapi.testclient import TestClient

from backend.app import create_app
from backend.profiles import ProfileStore


def test_database_path_environment_override_is_used(tmp_path, monkeypatch):
    database_path = tmp_path / "configured.sqlite3"
    monkeypatch.setenv("OWNLYNX_DATABASE_PATH", str(database_path))

    app = create_app()

    assert app.state.database.path == database_path
    assert app.state.profile_store.database.path == database_path


def test_profiles_are_isolated_and_persisted(tmp_path):
    store = ProfileStore(tmp_path)
    store.ensure_default()
    default = store.active()
    person = store.create("Alex")
    person.profile.bindings["fist"].enabled = False
    store.save(person)

    reloaded = ProfileStore(tmp_path)
    assert reloaded.active().id == default.id
    assert reloaded.get(person.id).profile.bindings["fist"].enabled is False
    assert reloaded.get(default.id).profile.bindings["fist"].enabled is True


def test_profile_api_create_activate_delete_and_not_found(tmp_path):
    app = create_app(profile_directory=tmp_path)
    with TestClient(app) as client:
        assert client.post(
            "/api/auth/register",
            json={"name": "Alex", "email": "alex@example.test", "password": "correct horse battery"},
        ).status_code == 201
        created = client.post("/api/profiles", json={"name": "Alex"}).json()
        assert created["active"] is False
        assert client.post(f"/api/profiles/{created['id']}/activate").status_code == 200
        assert client.get("/api/recognition/status").json()["active_profile_id"] == created["id"]
        renamed = client.patch(f"/api/profiles/{created['id']}", json={"name": "Alex updated"})
        assert renamed.status_code == 200
        assert renamed.json()["name"] == "Alex updated"
        assert client.get("/api/recognition/status").json()["active_profile_name"] == "Alex updated"
        assert client.get("/api/profiles/missing").status_code == 404

        deleted = client.delete(f"/api/profiles/{created['id']}")
        assert deleted.status_code == 200
        assert deleted.json()["active_profile_id"] != created["id"]
        assert client.delete(f"/api/profiles/{deleted.json()['active_profile_id']}").status_code == 409


def test_health_and_recognition_only_gesture_list(tmp_path):
    app = create_app(profile_directory=tmp_path)
    with TestClient(app) as client:
        health = client.get("/api/health").json()
        assert health["status"] == "ok"
        assert health["version"]
        assert client.get("/api/gestures").status_code == 401
        client.post(
            "/api/auth/register",
            json={"name": "Alex", "email": "alex@example.test", "password": "correct horse battery"},
        )
        gestures = client.get("/api/gestures").json()
        assert {item["id"] for item in gestures} >= {"FIST", "OPEN_PALM"}
        assert all("steps" not in item for item in gestures)
        assert client.get("/api/camera/status").json()["state"] == "stopped"

