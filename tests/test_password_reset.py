import pytest
from fastapi.testclient import TestClient

from backend.app import create_app
from backend.auth import AuthStore, InvalidCredentials
from backend.database import Database
from backend.reset_password import main as reset_password_main


def test_desktop_registration_does_not_depend_on_email_delivery(tmp_path):
    app = create_app(database_path=tmp_path / "desktop-register.sqlite3")
    with TestClient(app) as client:
        response = client.post(
            "/api/desktop/auth/register",
            json={"name": "Person", "email": "person@example.test", "password": "Abcd123!"},
        )
        assert response.status_code == 201, response.text
        assert "httponly" in response.headers["set-cookie"].lower()
        assert client.get("/api/auth/me").json()["user"]["email"] == "person@example.test"


def test_local_password_reset_command_updates_password_and_revokes_sessions(tmp_path, monkeypatch, capsys):
    database_path = tmp_path / "local-reset.sqlite3"
    monkeypatch.setenv("OWLNYX_DATABASE_PATH", str(database_path))
    store = AuthStore(Database(database_path))
    user = store.register("person@example.test", "Person", "Oldpass!8")
    session_token, _ = store.create_session(user.id)
    password_inputs = iter(("Newpass!8", "Newpass!8"))
    monkeypatch.setattr("backend.reset_password.getpass.getpass", lambda _prompt: next(password_inputs))

    assert reset_password_main(["person@example.test"]) == 0
    assert "All sessions" in capsys.readouterr().out
    assert store.user_for_session(session_token) is None
    with pytest.raises(InvalidCredentials):
        store.login("person@example.test", "Oldpass!8")
    assert store.login("person@example.test", "Newpass!8").email == "person@example.test"


def test_local_password_reset_rejects_mismatched_confirmation(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("OWLNYX_DATABASE_PATH", str(tmp_path / "local-reset-mismatch.sqlite3"))
    password_inputs = iter(("Newpass!8", "Different!8"))
    monkeypatch.setattr("backend.reset_password.getpass.getpass", lambda _prompt: next(password_inputs))

    assert reset_password_main(["person@example.test"]) == 1
    assert "Passwords do not match." in capsys.readouterr().err
