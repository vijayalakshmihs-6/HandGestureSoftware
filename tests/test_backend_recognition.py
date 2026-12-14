import threading
import time

from fastapi.testclient import TestClient

from backend.app import create_app
from backend.demo import DemoCamera, DemoDetector, DemoScript
from backend.recognition import RecognitionService
from config import AppConfig
from gesture_control.profile import Profile
from gesture_control.stability import GestureStabilizer
from tests.backend_helpers import DemoRun, register, wait_for
from tests.test_backend_events import FakeCamera, FakeDetector


def test_a_new_camera_owner_never_sees_the_previous_owners_hand(tmp_path):
    app = create_app(profile_directory=tmp_path, detector_factory=FakeDetector, camera_factory=FakeCamera)
    service = app.state.recognition_service
    with TestClient(app) as first, TestClient(app) as second:
        register(first, "first@example.test")
        register(second, "second@example.test")
        first.post("/api/recognition/start")
        assert wait_for(lambda: service.status()["latest_event"] is not None)
        first.post("/api/recognition/stop")
        assert service.status()["latest_event"] is not None

        never_ran = threading.Event()

        class SlowDetector(FakeDetector):
            def __init__(self, *args):
                never_ran.wait(2)
                super().__init__(*args)

        service._detector_factory = SlowDetector
        assert second.post("/api/recognition/start").status_code == 200
        assert second.get("/api/recognition/status").json()["latest_event"] is None
        never_ran.set()
        second.post("/api/recognition/stop")


def test_ready_made_poses_use_their_own_hold_time():
    service = RecognitionService(AppConfig(), "p", "P", Profile(), lambda _event: None)
    profile = Profile()
    profile.bindings["open_app"].hold_frames = 11
    stabilizer = GestureStabilizer(AppConfig().stability)
    service._prepare_profile(profile, stabilizer)
    assert stabilizer.cfg.hold_frames["pose:thumbs_up"] == 11
    assert stabilizer.cfg.hold_frames["pose:thumbs_down"] == profile.bindings["open_website"].hold_frames


def test_frames_without_a_hand_are_reported_sparingly():
    events = []
    run = DemoRun(cycles=1)
    service = RecognitionService(
        AppConfig(), "p", "P", Profile(), events.append,
        detector_factory=run.detector_factory, camera_factory=run.camera_factory,
    )
    service.start("user")
    assert run.camera.finished.wait(20)
    service.stop()
    idle = [event for event in events if not event["detected"]]
    hands = [event for event in events if event["detected"]]
    # The demo has about 7 seconds with no hand, which at 30 FPS would be about 200 events.
    assert 0 < len(idle) < 60
    assert len(hands) > 300


def test_stopping_while_the_camera_opens_never_reports_running():
    opened = threading.Event()
    release = threading.Event()

    class SlowCamera(FakeCamera):
        def start(self):
            opened.set()
            release.wait(2)
            return self

    service = RecognitionService(
        AppConfig(), "p", "P", Profile(), lambda _event: None, detector_factory=FakeDetector, camera_factory=SlowCamera
    )
    service.start("user")
    assert opened.wait(2)
    states = []
    stopper = threading.Thread(target=lambda: states.append(service.stop()["state"]))
    stopper.start()
    assert wait_for(lambda: service.status()["state"] == "stopping")
    release.set()
    stopper.join(3)
    assert states == ["stopped"]


def test_a_failing_hook_does_not_stop_recognition():
    run = DemoRun(cycles=1)
    events = []

    def broken(*_args):
        raise RuntimeError("database is locked")

    service = RecognitionService(
        AppConfig(), "p", "P", Profile(), events.append,
        detector_factory=run.detector_factory, camera_factory=run.camera_factory,
    )
    service.hooks.gesture = broken
    service.hooks.session_started = broken
    service.start("user")
    assert run.camera.finished.wait(20)
    assert service.status()["state"] == "running"
    service.stop()
    assert service.status()["state"] == "stopped"


def test_demo_camera_draws_frames_and_matches_its_detector():
    script = DemoScript()
    camera = DemoCamera(script, fps=60).start()
    detector = DemoDetector(script)
    seen_hand = False
    deadline = time.monotonic() + 3
    while time.monotonic() < deadline and not seen_hand:
        frame = camera.read(timeout=0.5)
        assert frame is not None and frame.bgr.shape == (480, 640, 3)
        hand = detector.detect(frame.rgb, frame.timestamp)
        seen_hand = hand is not None
    camera.stop()
    assert seen_hand
    assert camera.read(timeout=0.1) is None


def test_demo_source_runs_without_a_webcam_or_model(tmp_path):
    app = create_app(profile_directory=tmp_path)
    with TestClient(app) as client:
        register(client)
        started = client.post("/api/recognition/start", json={"source": "demo"})
        assert started.status_code == 200
        assert wait_for(lambda: client.get("/api/camera/status").json()["state"] == "connected")
        assert client.get("/api/recognition/status").json()["source"] == "demo"
        assert wait_for(lambda: app.state.recognition_service.preview_frame() is not None)
        assert client.post("/api/recognition/stop").json()["state"] == "stopped"
        assert client.post("/api/recognition/start", json={"source": "satellite"}).status_code == 422
