from fastapi.testclient import TestClient

from backend.app import create_app
from backend.history import HistoryStore
from tests.backend_helpers import DEMO_GESTURES, DemoRun, register, wait_for


def run_demo_session(tmp_path):
    run = DemoRun()
    app = create_app(
        profile_directory=tmp_path, detector_factory=run.detector_factory, camera_factory=run.camera_factory
    )
    return app, run


def test_a_session_records_recognized_gestures_and_timing(tmp_path):
    app, run = run_demo_session(tmp_path)
    with TestClient(app) as client:
        register(client)
        assert client.post("/api/recognition/start").status_code == 200
        assert run.camera.finished.wait(20)
        assert client.post("/api/recognition/stop").json()["state"] == "stopped"

        activity = client.get("/api/activity").json()
        assert [item["gesture_id"] for item in reversed(activity)] == DEMO_GESTURES
        assert {item["name"] for item in activity} >= {"Fist", "Thumbs up", "Swipe right"}
        assert all(item["handedness"] == "Right" for item in activity)

        sessions = client.get("/api/recognition/sessions").json()
        assert len(sessions) == 1
        session = sessions[0]
        assert session["gestures"] == len(DEMO_GESTURES)
        assert session["end_reason"] == "stopped"
        assert 0 < session["detection_rate"] < 1
        assert session["avg_latency_ms"] is not None

        summary = client.get("/api/stats/summary", params={"days": 7, "utc_offset_minutes": 330}).json()
        assert summary["sessions"] == 1
        assert summary["gestures"] == len(DEMO_GESTURES)
        assert len(summary["daily"]) == 7
        assert summary["daily"][-1]["gestures"] == len(DEMO_GESTURES)
        assert sum(summary["by_hour"]) == len(DEMO_GESTURES)
        assert {item["gesture_id"] for item in summary["top_gestures"]} == set(DEMO_GESTURES)

        page = client.get("/api/activity", params={"limit": 2}).json()
        older = client.get("/api/activity", params={"limit": 50, "before": page[-1]["id"]}).json()
        assert len(page) == 2 and len(older) == len(DEMO_GESTURES) - 2

        cleared = client.delete("/api/activity").json()["deleted"]
        assert cleared == {"gestures": len(DEMO_GESTURES), "sessions": 1}
        assert client.get("/api/activity").json() == []


def test_history_is_private_to_each_user(tmp_path):
    app, run = run_demo_session(tmp_path)
    with TestClient(app) as owner, TestClient(app) as other:
        register(owner, "owner@example.test")
        register(other, "other@example.test")
        owner.post("/api/recognition/start")
        assert run.camera.finished.wait(20)
        owner.post("/api/recognition/stop")
        assert len(owner.get("/api/activity").json()) == len(DEMO_GESTURES)
        assert other.get("/api/activity").json() == []
        assert other.get("/api/recognition/sessions").json() == []
        assert other.get("/api/stats/summary").json()["gestures"] == 0


def test_websocket_pushes_status_and_recognized_gestures(tmp_path):
    app, run = run_demo_session(tmp_path)
    with TestClient(app) as client:
        register(client)
        with client.websocket_connect("/api/ws/recognition") as websocket:
            assert websocket.receive_json()["type"] == "status"
            client.post("/api/recognition/start")
            seen = []
            while len([m for m in seen if m["type"] == "gesture"]) < len(DEMO_GESTURES):
                seen.append(websocket.receive_json())
            client.post("/api/recognition/stop")
    gestures = [message for message in seen if message["type"] == "gesture"]
    assert [message["gesture_id"] for message in gestures] == DEMO_GESTURES
    assert all(message["id"] and message["session_id"] for message in gestures)
    assert any(message["type"] == "status" and message["recognition"]["state"] == "running" for message in seen)
    frames = [message for message in seen if message["type"] == "recognition" and message["detected"]]
    assert any(0 < frame["hold_progress"] < 1 and frame["candidate_label"] for frame in frames)


def test_sessions_left_open_by_a_crash_are_closed_on_start(tmp_path):
    app, _run = run_demo_session(tmp_path)
    with TestClient(app) as client:
        user = register(client)
    history = HistoryStore(app.state.database)
    session_id = history.start_session(user["id"], "profile", "Default", "camera")
    restarted = create_app(profile_directory=tmp_path)
    with TestClient(restarted) as client:
        client.post("/api/auth/login", json={"email": "person@example.test", "password": "correct horse battery"})
        session = next(item for item in client.get("/api/recognition/sessions").json() if item["id"] == session_id)
    assert session["end_reason"] == "interrupted"
    assert session["ended_at"] is not None


def test_live_metrics_are_reported_while_running(tmp_path):
    run = DemoRun(cycles=8)
    app = create_app(
        profile_directory=tmp_path, detector_factory=run.detector_factory, camera_factory=run.camera_factory
    )
    with TestClient(app) as client:
        register(client)
        client.post("/api/recognition/start")
        assert wait_for(lambda: (client.get("/api/recognition/status").json()["metrics"] or {}).get("frames", 0) > 0)
        status = client.get("/api/recognition/status").json()
        assert status["source"] == "camera"
        assert status["session_id"]
        metrics = status["metrics"]
        assert set(metrics) >= {"fps", "latency_ms", "latency_p95_ms", "hand_rate", "uptime_s", "gestures"}
        client.post("/api/recognition/stop")
        assert client.get("/api/recognition/status").json()["metrics"] is None
