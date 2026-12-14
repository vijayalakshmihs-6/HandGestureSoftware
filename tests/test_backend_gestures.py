import json

import pytest
from fastapi.testclient import TestClient

from backend.app import create_app
from backend.profiles import parse_export
from gesture_control.profile import profile_from_dict
from gesture_control.steps import APP, HOTKEY, SYSTEM, TEXT
from tests.backend_helpers import register
from tests.test_backend_enrollment import open_palm_sample


@pytest.fixture
def client(tmp_path):
    app = create_app(profile_directory=tmp_path)
    with TestClient(app) as test_client:
        register(test_client)
        test_client.profile_id = test_client.get("/api/profiles").json()[0]["id"]
        yield test_client


def gestures(client) -> dict:
    return {item["id"]: item for item in client.get(f"/api/profiles/{client.profile_id}/gestures").json()}


def enroll_open_palm(client, name="Wave") -> dict:
    # An open palm is a built-in, so it has to be off before it can be recorded as your own.
    client.patch(f"/api/profiles/{client.profile_id}/gestures/OPEN_PALM", json={"enabled": False})
    response = client.post(
        f"/api/profiles/{client.profile_id}/gestures/enroll", json={"name": name, "samples": [open_palm_sample()] * 20}
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_gesture_list_describes_every_built_in(client):
    rows = gestures(client)
    assert {"OPEN_PALM", "FIST", "PEACE", "POINTER", "PINCH", "SWIPE_RIGHT", "SWIPE_LEFT"} <= set(rows)
    assert rows["pose:thumbs_up"]["name"] == "Thumbs up"
    assert rows["pose:thumbs_up"]["kind"] == "builtin_pose"
    assert rows["SWIPE_LEFT"]["kind"] == "builtin_motion"
    assert rows["FIST"]["desktop_default"] == "Play / pause"
    assert len(rows["FIST"]["outline"]) == 21
    assert all(row["description"] for row in rows.values())


def test_built_ins_can_be_turned_off_but_not_renamed_or_deleted(client):
    url = f"/api/profiles/{client.profile_id}/gestures"
    turned_off = client.patch(f"{url}/PEACE", json={"enabled": False})
    assert turned_off.status_code == 200
    assert turned_off.json()["enabled"] is False
    assert client.patch(f"{url}/FIST", json={"name": "Punch"}).status_code == 422
    assert client.delete(f"{url}/FIST").status_code == 422
    stored = client.app.state.profile_store.get(client.profile_id, client.get("/api/auth/me").json()["user"]["id"])
    assert not stored.profile.bindings["peace"].enabled and not stored.profile.bindings["peace_left"].enabled
    assert stored.profile.bindings["fist"].enabled


def test_an_enabled_built_in_pose_cannot_be_recorded_again(client):
    response = client.post(
        f"/api/profiles/{client.profile_id}/gestures/enroll",
        json={"name": "Hi", "samples": [open_palm_sample()] * 20},
    )
    assert response.status_code == 422
    assert "Open palm" in response.json()["detail"]
    created = enroll_open_palm(client)
    assert created["kind"] == "custom" and len(created["outline"]) == 21
    duplicate_name = client.post(
        f"/api/profiles/{client.profile_id}/gestures/enroll", json={"name": "wave", "samples": [open_palm_sample()] * 20}
    )
    assert duplicate_name.status_code == 409


@pytest.mark.parametrize(
    ("action_type", "config", "message"),
    [
        ("launch_rocket", {}, "Unknown action type"),
        ("open_url", {"url": "javascript:alert(1)"}, "https://"),
        ("open_url", {"url": "https://"}, "https://"),
        ("keyboard_shortcut", {"keys": "ctrl+banana"}, "Unknown key"),
        ("system", {"action": "format_disk"}, "built-in action"),
        ("launch_app", {"path": "   "}, "app to open"),
        ("type_text", {"text": ""}, "text to type"),
        ("type_text", {"text": 5}, "must be text"),
    ],
)
def test_mappings_are_checked_before_they_are_stored(client, action_type, config, message):
    response = client.put(
        f"/api/profiles/{client.profile_id}/mappings/FIST",
        json={"action_type": action_type, "action_config": config, "enabled": True},
    )
    assert response.status_code == 422
    assert message in response.json()["detail"]


def test_mappings_are_normalised_and_summarised(client):
    url = f"/api/profiles/{client.profile_id}/mappings"
    shortcut = client.put(
        f"{url}/PEACE", json={"action_type": "keyboard_shortcut", "action_config": {"keys": "Control + Shift + S"}}
    ).json()
    assert shortcut["action_config"] == {"keys": "ctrl+shift+s"}
    assert shortcut["summary"] == "Press Ctrl+Shift+S"
    text = client.put(f"{url}/FIST", json={"action_type": "type_text", "action_config": {"text": "secret"}}).json()
    assert text["summary"] == "Type text"  # What is typed may be private, so it is not repeated.
    swipe = client.put(f"{url}/SWIPE_LEFT", json={"action_type": "system", "action_config": {"action": "tab_previous"}})
    assert swipe.json()["summary"] == "Previous browser tab"
    assert client.put(f"{url}/not-a-gesture", json={"action_type": "none"}).status_code == 404


def test_action_catalog_lists_types_and_built_in_actions(client):
    catalog = client.get("/api/actions").json()
    assert {item["id"] for item in catalog["types"]} >= {"none", "system", "keyboard_shortcut", "open_url"}
    assert {"id": "play_pause", "label": "Play / pause"} in catalog["system_actions"]


def test_export_and_import_round_trip_with_remapped_gestures(client):
    custom = enroll_open_palm(client)
    url = f"/api/profiles/{client.profile_id}"
    client.put(f"{url}/mappings/{custom['id']}", json={"action_type": "open_url", "action_config": {"url": "https://a.test"}, "enabled": True})
    client.put(f"{url}/mappings/FIST", json={"action_type": "system", "action_config": {"action": "mute"}})
    client.patch(f"{url}/settings", json={"swipe_distance": 0.3})

    exported = client.get(f"{url}/export")
    assert exported.headers["content-disposition"] == 'attachment; filename="owlnyx-default.json"'
    data = exported.json()
    assert data["format"] == "owlnyx-profile"
    assert "samples" not in json.dumps(data)

    imported = client.post("/api/profiles/import", json={"data": data})
    assert imported.status_code == 201, imported.text
    copy = imported.json()
    assert copy["name"] == "Default (2)"
    new_custom = next(item for item in copy["gestures"] if item["kind"] == "custom")
    assert new_custom["id"] != custom["id"] and new_custom["name"] == "Wave"
    mappings = {item["gesture_id"]: item for item in client.get(f"/api/profiles/{copy['id']}/mappings").json()}
    assert mappings[new_custom["id"]]["action_config"] == {"url": "https://a.test"}
    assert mappings["FIST"]["action_config"] == {"action": "mute"}
    assert client.get(f"/api/profiles/{copy['id']}/settings").json()["swipe_distance"] == 0.3
    assert next(item for item in copy["gestures"] if item["id"] == "OPEN_PALM")["enabled"] is False


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda d: d.update(format="something-else"), "not an Owlnyx profile"),
        (lambda d: d.update(version=99), "newer version"),
        (lambda d: d["gestures"][0].update(template=[1.0]), "unreadable recording"),
        (lambda d: d["gestures"][0].update(threshold=float("nan")), "Threshold"),
        (lambda d: d["mappings"].append({"gesture": "ghost", "action_type": "none"}), "not in this profile"),
        (lambda d: d["mappings"].append({"gesture": "FIST", "action_type": "open_url", "action_config": {}}), "https"),
        (lambda d: d["settings"].update(swipe_distance=5), "Swipe distance"),
    ],
)
def test_imports_are_checked_before_anything_is_written(client, change, message):
    enroll_open_palm(client)
    data = client.get(f"/api/profiles/{client.profile_id}/export").json()
    change(data)
    with pytest.raises(ValueError, match=message):
        parse_export(data)
    before = len(client.get("/api/profiles").json())
    if "nan" not in repr(data):
        assert client.post("/api/profiles/import", json={"data": data}).status_code == 422
    assert len(client.get("/api/profiles").json()) == before


def test_duplicate_copies_gestures_and_mappings(client):
    custom = enroll_open_palm(client)
    client.put(
        f"/api/profiles/{client.profile_id}/mappings/{custom['id']}",
        json={"action_type": "keyboard_shortcut", "action_config": {"keys": "ctrl+c"}},
    )
    copy = client.post(f"/api/profiles/{client.profile_id}/duplicate").json()
    assert copy["name"] == "Default copy"
    assert copy["active"] is False
    copied = next(item for item in copy["gestures"] if item["kind"] == "custom")
    assert copied["id"] != custom["id"]
    assert client.get(f"/api/profiles/{copy['id']}/mappings").json()[0]["gesture_id"] == copied["id"]
    assert client.post(f"/api/profiles/{client.profile_id}/duplicate").json()["name"] == "Default copy (2)"


def test_desktop_download_turns_mappings_into_steps(client):
    custom = enroll_open_palm(client)
    url = f"/api/profiles/{client.profile_id}/mappings"
    client.put(f"{url}/FIST", json={"action_type": "keyboard_shortcut", "action_config": {"keys": "ctrl+z"}, "enabled": True})
    client.put(f"{url}/PEACE", json={"action_type": "system", "action_config": {"action": "mute"}, "enabled": False})
    client.put(f"{url}/pose:thumbs_up", json={"action_type": "launch_app", "action_config": {"path": "notepad.exe"}, "enabled": True})
    client.put(f"{url}/{custom['id']}", json={"action_type": "type_text", "action_config": {"text": "hi"}, "enabled": True})

    response = client.get(f"/api/profiles/{client.profile_id}/export/desktop")
    assert response.headers["content-disposition"] == 'attachment; filename="settings.json"'
    profile = profile_from_dict(response.json())
    assert [(s.type, s.value) for s in profile.bindings["fist"].steps] == [(HOTKEY, "ctrl+z")]
    assert [(s.type, s.value) for s in profile.bindings["peace"].steps] == [(SYSTEM, "desktop_next")]  # Disabled.
    assert [(s.type, s.value) for s in profile.bindings["open_app"].steps] == [(APP, "notepad.exe")]
    assert [(s.type, s.value) for s in profile.find_custom(custom["id"]).steps] == [(TEXT, "hi")]
    # Typing stays off until it is allowed in the desktop app.
    assert profile.permissions["typing"] is False
