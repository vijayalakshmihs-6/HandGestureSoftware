from pathlib import Path

import numpy as np
from fastapi.testclient import TestClient

from backend.app import create_app
from backend.profiles import ProfileStore

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "real_hand_landmarks.npz"


def open_palm_sample():
    fixture = np.load(FIXTURE_PATH)
    case = next(
        key.rsplit("|", 1)[0]
        for key in fixture.files
        if key.startswith("OPEN_PALM|") and key.endswith("|world")
    )
    return {
        "image": fixture[f"{case}|image"].astype(float).tolist(),
        "world": fixture[f"{case}|world"].astype(float).tolist(),
        "aspect": float(fixture[f"{case}|aspect"]),
    }


def test_enrollment_validates_sample_count_and_landmark_shapes(tmp_path):
    app = create_app(profile_directory=tmp_path)
    sample = open_palm_sample()
    with TestClient(app) as client:
        client.post(
            "/api/auth/register",
            json={"name": "Tester", "email": "tester@example.test", "password": "correct horse battery"},
        )
        profile_id = client.post("/api/profiles", json={"name": "Tester"}).json()["id"]
        assert client.post(
            f"/api/profiles/{profile_id}/gestures/enroll",
            json={"name": "Pose", "samples": [sample] * 19},
        ).status_code == 422

        invalid = dict(sample, image=sample["image"][:-1])
        response = client.post(
            f"/api/profiles/{profile_id}/gestures/enroll",
            json={"name": "Pose", "samples": [invalid] * 20},
        )
        assert response.status_code == 422
        assert "21" in response.json()["detail"]


def test_custom_gesture_enrollment_persists_per_profile(tmp_path):
    app = create_app(profile_directory=tmp_path)
    store = app.state.profile_store
    sample = open_palm_sample()

    with TestClient(app) as client:
        client.post(
            "/api/auth/register",
            json={"name": "Tester", "email": "tester@example.test", "password": "correct horse battery"},
        )
        user_id = client.get("/api/auth/me").json()["user"]["id"]
        person = store.create("Tester", user_id)
        for binding in person.profile.bindings.values():
            binding.enabled = False
        store.save(person, user_id)
        response = client.post(
            f"/api/profiles/{person.id}/gestures/enroll",
            json={"name": "My pose", "samples": [sample] * 20},
        )
        assert response.status_code == 201, response.text
        gesture_id = response.json()["id"]
        assert response.json()["samples_used"] == 20
        edited = client.patch(
            f"/api/profiles/{person.id}/gestures/{gesture_id}",
            json={"name": "My saved pose", "enabled": False},
        )
        assert edited.status_code == 200
        assert edited.json()["sample_count"] == 20
        persisted = ProfileStore(tmp_path).get(person.id, user_id)
        saved = persisted.profile.find_custom(gesture_id)
        assert saved is not None
        assert saved.name == "My saved pose"
        assert saved.sample_count == 20
        assert saved.enabled is False
        assert client.delete(
            f"/api/profiles/{person.id}/gestures/{gesture_id}"
        ).status_code == 200

    persisted = ProfileStore(tmp_path).get(person.id, user_id)
    assert persisted.profile.find_custom(gesture_id) is None
    assert ProfileStore(tmp_path).active("00000000-0000-0000-0000-000000000001").profile.find_custom(gesture_id) is None

