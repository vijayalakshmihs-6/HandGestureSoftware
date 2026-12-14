import asyncio
import threading
import time
from pathlib import Path

import numpy as np
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from backend.app import EventHub, create_app
from backend.recognition import RecognitionService
from config import AppConfig
from gesture_control.capture import Frame
from gesture_control.detection import HandData
from gesture_control.profile import Profile

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "real_hand_landmarks.npz"


def open_palm_hand():
    fixture = np.load(FIXTURE_PATH)
    case = next(
        key.rsplit("|", 1)[0]
        for key in fixture.files
        if key.startswith("OPEN_PALM|") and key.endswith("|world")
    )
    world = fixture[f"{case}|world"].astype(float)
    image = fixture[f"{case}|image"].astype(float)
    aspect = float(fixture[f"{case}|aspect"])
    return HandData(image, world, image, aspect, "Right", 0.98)


class FakeDetector:
    def __init__(self, _detection_config, _filter_config):
        self.hand = open_palm_hand()
        self.frames = 0

    def detect(self, _rgb, _timestamp):
        self.frames += 1
        return self.hand if self.frames <= 8 else None

    def reset_filters(self):
        pass

    def close(self):
        pass


class FakeCamera:
    def __init__(self, _capture_config):
        self._stopped = threading.Event()
        self._frames = 0
        self._image = np.zeros((480, 640, 3), dtype=np.uint8)

    def start(self):
        return self

    def read(self, timeout=1.0):
        if self._stopped.is_set():
            return None
        if self._frames >= 12:
            self._stopped.wait(min(timeout, 0.01))
            return None
        self._frames += 1
        return Frame(self._image, self._image, time.monotonic())

    def stop(self):
        self._stopped.set()


def test_recognition_events_include_only_supported_fields():
    observed = []
    received = threading.Event()
    hand_lost = threading.Event()

    def on_event(event):
        observed.append(event)
        if event["gesture_label"]:
            received.set()
        if not event["detected"]:
            hand_lost.set()

    service = RecognitionService(
        AppConfig(),
        "test",
        "Test",
        Profile(),
        on_event,
        detector_factory=FakeDetector,
        camera_factory=FakeCamera,
    )
    try:
        service.start()
        assert received.wait(3)
        preview = service.preview_frame()
        assert preview is not None
        assert preview[1].startswith(b"\xff\xd8")
        assert hand_lost.wait(3)
        service.stop()
    finally:
        service.stop()

    event = next(item for item in observed if item["gesture_label"] == "OPEN_PALM")
    assert event["detected"] is True
    assert event["handedness"] == "Right"
    assert event["confidence"] == 0.98
    assert len(event["landmarks"]["image"]) == 21
    assert len(event["landmarks"]["world"]) == 21
    assert "gesture_confidence" not in event
    assert any(item["detected"] is False and "confidence" not in item for item in observed)
    assert service.preview_frame() is None


def test_camera_preview_requires_authentication_and_active_owner(tmp_path):
    app = create_app(profile_directory=tmp_path)
    with TestClient(app) as client:
        assert client.get("/api/camera/stream").status_code == 401
        client.post(
            "/api/auth/register",
            json={"name": "Viewer", "email": "preview@example.test", "password": "correct horse battery"},
        )
        response = client.get("/api/camera/stream")
        assert response.status_code == 409


def test_websocket_streams_event_and_removes_disconnected_client(tmp_path):
    app = create_app(profile_directory=tmp_path)
    with TestClient(app) as client:
        user = client.post(
            "/api/auth/register",
            json={"name": "Viewer", "email": "viewer@example.test", "password": "correct horse battery"},
        ).json()["user"]
        with client.websocket_connect("/api/ws/recognition") as websocket:
            hello = websocket.receive_json()
            assert hello["type"] == "status"
            assert hello["recognition"]["state"] == "stopped"
            app.state.event_hub.publish(user["id"],
                {
                    "sequence": 1,
                    "gesture_label": "PEACE",
                    "detected": True,
                    "timestamp": "2026-11-28T00:00:00+00:00",
                }
            )
            assert websocket.receive_json()["gesture_label"] == "PEACE"
        assert not app.state.event_hub._queues


def test_websocket_requires_authentication(tmp_path):
    app = create_app(profile_directory=tmp_path)
    with TestClient(app) as client:
        try:
            with client.websocket_connect("/api/ws/recognition"):
                raise AssertionError("An unauthenticated WebSocket was accepted.")
        except WebSocketDisconnect as exc:
            assert exc.code == 4401


def test_event_hub_only_sends_to_the_camera_owner():
    async def verify() -> None:
        hub = EventHub()
        owner_queue = hub.subscribe("owner")
        other_queue = hub.subscribe("other-user")
        event = {"sequence": 3, "gesture_label": "PEACE", "detected": True}

        hub._publish_on_loop("owner", event)

        assert owner_queue.get_nowait() == event
        assert other_queue.empty()

    asyncio.run(verify())


def test_camera_start_is_owner_scoped_and_rejects_competing_user(tmp_path):
    app = create_app(
        profile_directory=tmp_path,
        detector_factory=FakeDetector,
        camera_factory=FakeCamera,
    )
    with TestClient(app) as first, TestClient(app) as second:
        first_user = first.post(
            "/api/auth/register",
            json={"name": "First", "email": "first@example.test", "password": "correct horse battery"},
        ).json()["user"]
        second_user = second.post(
            "/api/auth/register",
            json={"name": "Second", "email": "second@example.test", "password": "correct horse battery"},
        ).json()["user"]
        first_profile = first.get("/api/profiles").json()[0]
        second_profile = second.get("/api/profiles").json()[0]
        assert first_profile["id"] != second_profile["id"]

        started = first.post("/api/recognition/start")
        assert started.status_code == 200
        competing = second.post("/api/recognition/start")
        assert competing.status_code == 409
        assert app.state.recognition_service.owner_user_id == first_user["id"]
        assert app.state.recognition_service.status()["active_profile_id"] == first_profile["id"]
        assert second.get("/api/recognition/status").json()["active_profile_id"] == second_profile["id"]
        assert first.post("/api/recognition/stop").status_code == 200
        assert second_user["id"] != first_user["id"]


def test_authenticated_websocket_receives_real_recognition_pipeline_events(tmp_path):
    app = create_app(
        profile_directory=tmp_path,
        detector_factory=FakeDetector,
        camera_factory=FakeCamera,
    )
    with TestClient(app) as client:
        client.post(
            "/api/auth/register",
            json={"name": "Viewer", "email": "pipeline@example.test", "password": "correct horse battery"},
        )
        with client.websocket_connect("/api/ws/recognition") as websocket:
            response = client.post("/api/recognition/start")
            assert response.status_code == 200
            received = []
            while len([message for message in received if message["type"] == "recognition"]) < 8:
                received.append(websocket.receive_json())
            client.post("/api/recognition/stop")

    events = [message for message in received if message["type"] == "recognition"]
    hand_event = next(event for event in events if event["detected"])
    assert hand_event["landmarks"]["image"]
    assert hand_event["handedness"] == "Right"
    assert hand_event["confidence"] == 0.98
    assert "action_executed" not in hand_event


def test_missing_model_is_reported_in_recognition_and_camera_status():
    def missing_model(_detection_config, _filter_config):
        raise FileNotFoundError("hand model missing")

    service = RecognitionService(
        AppConfig(),
        "test",
        "Test",
        Profile(),
        lambda _event: None,
        detector_factory=missing_model,
        camera_factory=FakeCamera,
    )
    service.start()
    deadline = time.monotonic() + 3
    while service.status()["state"] == "starting" and time.monotonic() < deadline:
        time.sleep(0.01)

    assert service.status()["state"] == "error"
    assert service.status()["error"] == "hand model missing"
    assert service.camera_status()["state"] == "error"


def test_camera_open_failure_is_reported():
    class ClosedCamera:
        def __init__(self, _capture_config):
            pass

        def start(self):
            raise RuntimeError("camera unavailable")

        def stop(self):
            pass

    service = RecognitionService(
        AppConfig(),
        "test",
        "Test",
        Profile(),
        lambda _event: None,
        detector_factory=FakeDetector,
        camera_factory=ClosedCamera,
    )
    service.start()
    deadline = time.monotonic() + 3
    while service.status()["state"] == "starting" and time.monotonic() < deadline:
        time.sleep(0.01)

    assert service.status()["state"] == "error"
    assert service.status()["error"] == "camera unavailable"
    assert service.camera_status()["state"] == "error"

