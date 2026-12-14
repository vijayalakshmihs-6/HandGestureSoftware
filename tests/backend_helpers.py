"""Shared pieces for the web backend tests."""

from __future__ import annotations

import threading
import time

import numpy as np
from fastapi.testclient import TestClient

from backend.demo import _CYCLE_S, DemoDetector, DemoScript
from gesture_control.capture import Frame

PASSWORD = "correct horse battery"
# The gestures one pass of the demo script makes, in order.
DEMO_GESTURES = ["FIST", "PEACE", "pose:thumbs_up", "SWIPE_RIGHT", "POINTER", "pose:thumbs_down"]


def register(client: TestClient, email: str = "person@example.test", name: str = "Person") -> dict:
    response = client.post("/api/auth/register", json={"name": name, "email": email, "password": PASSWORD})
    assert response.status_code == 201, response.text
    return response.json()["user"]


class FastCamera:
    """Delivers frames as fast as they are read, with timestamps 1/30 s apart, then stops."""

    def __init__(self, script: DemoScript, frames: int) -> None:
        self.script = script
        self.remaining = frames
        self.count = 0
        self.finished = threading.Event()
        self._image = np.zeros((48, 64, 3), dtype=np.uint8)

    def start(self) -> FastCamera:
        return self

    def read(self, timeout: float = 1.0) -> Frame | None:
        if self.remaining <= 0:
            self.finished.set()
            time.sleep(min(timeout, 0.01))
            return None
        self.remaining -= 1
        self.count += 1
        return Frame(self._image, self._image, self.script.start + self.count / 30)

    def stop(self) -> None:
        self.remaining = 0


class DemoRun:
    """detector_factory and camera_factory for one fast pass of the demo script."""

    def __init__(self, cycles: float = 1.0) -> None:
        self.script = DemoScript(start=1000.0)
        self.camera = FastCamera(self.script, int(_CYCLE_S * 30 * cycles) + 10)

    def detector_factory(self, _detection, _filters) -> DemoDetector:
        return DemoDetector(self.script)

    def camera_factory(self, _capture) -> FastCamera:
        return self.camera


def wait_for(condition, timeout: float = 5.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if condition():
            return True
        time.sleep(0.01)
    return condition()
