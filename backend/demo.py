"""A demo camera: plays back real hand landmarks so the web app can be tried without a webcam.

Nothing here opens a camera. The camera draws a simple picture of the hand, and the detector returns the same
landmarks, so the rest of the pipeline (recognizer, custom matching, hold-to-confirm, swipes) runs unchanged.
"""

from __future__ import annotations

import math
import threading
import time
from dataclasses import dataclass

import cv2
import numpy as np

from backend.catalog import demo_poses
from gesture_control.capture import Frame
from gesture_control.detection import HandData
from gesture_control.recognizer import HAND_CONNECTIONS


@dataclass(frozen=True)
class Segment:
    pose: str | None  # None: no hand in view.
    duration_s: float
    sweep: float = 0.0  # Horizontal travel over the segment, as a fraction of the frame width.


# Each pose is held well past its hold-to-confirm time, with gaps so the stabilizer releases in between.
SCRIPT = (
    Segment(None, 1.0),
    Segment("OPEN_PALM", 2.0),
    Segment("FIST", 2.2),
    Segment(None, 0.8),
    Segment("PEACE", 2.2),
    Segment(None, 0.8),
    Segment("thumbs_up", 2.2),
    Segment(None, 0.8),
    Segment("OPEN_PALM", 0.8),
    Segment("OPEN_PALM", 0.22, sweep=0.42),
    Segment("OPEN_PALM", 0.9),
    Segment(None, 1.0),
    Segment("POINTER", 2.2),
    Segment(None, 0.8),
    Segment("thumbs_down", 2.2),
    Segment(None, 1.2),
)
_CYCLE_S = sum(segment.duration_s for segment in SCRIPT)
_HAND_HEIGHT = 0.46  # Of the frame height.


class DemoScript:
    """Where the demo hand is at a moment in time. Shared by the demo camera and detector."""

    def __init__(self, aspect: float = 4 / 3, start: float | None = None) -> None:
        self.aspect = aspect
        self.start = time.monotonic() if start is None else start
        self._poses = demo_poses()

    def sample(self, t: float) -> tuple[str | None, np.ndarray | None, np.ndarray | None]:
        """(pose, image landmarks as frame fractions, world landmarks) at time t."""
        elapsed = (t - self.start) % _CYCLE_S
        x_offset = 0.0
        for index, segment in enumerate(SCRIPT):
            if elapsed < segment.duration_s:
                if segment.pose is None:
                    return None, None, None
                if segment.sweep:
                    x_offset = -segment.sweep / 2 + segment.sweep * (elapsed / segment.duration_s)
                elif index > 0 and SCRIPT[index - 1].sweep:
                    x_offset = SCRIPT[index - 1].sweep / 2
                elif index + 1 < len(SCRIPT) and SCRIPT[index + 1].sweep:
                    x_offset = -SCRIPT[index + 1].sweep / 2
                return segment.pose, *self._place(segment.pose, t, x_offset)
            elapsed -= segment.duration_s
        return None, None, None

    def _place(self, pose: str, t: float, x_offset: float) -> tuple[np.ndarray, np.ndarray]:
        data = self._poses[pose]
        shape = np.asarray(data["shape"], dtype=np.float64)
        world = np.asarray(data["world"], dtype=np.float64)
        # A slow drift and a little tremor, so the hand looks held rather than pasted in.
        drift_x = 0.025 * math.sin(t * 0.9)
        drift_y = 0.02 * math.sin(t * 1.3 + 1.0)
        rng = np.random.default_rng(int(t * 1000) & 0xFFFFFFFF)
        image = np.empty_like(shape)
        image[:, 0] = (shape[:, 0] * _HAND_HEIGHT) / self.aspect + 0.5 + x_offset + drift_x
        image[:, 1] = shape[:, 1] * _HAND_HEIGHT + 0.5 + drift_y
        image[:, 2] = shape[:, 2] * _HAND_HEIGHT
        image[:, :2] += rng.normal(0.0, 0.0015, size=(21, 2))
        world = world + rng.normal(0.0, 0.0004, size=world.shape)
        return image, world


class DemoDetector:
    def __init__(self, script: DemoScript) -> None:
        self.script = script

    def detect(self, _rgb: np.ndarray, timestamp: float) -> HandData | None:
        pose, image, world = self.script.sample(timestamp)
        if pose is None:
            return None
        return HandData(image.copy(), world, image, self.script.aspect, "Right", 0.97)

    def reset_filters(self) -> None:
        pass

    def close(self) -> None:
        pass


class DemoCamera:
    """Draws frames at a steady rate. read() mirrors CameraStream.read()."""

    def __init__(self, script: DemoScript, width: int = 640, height: int = 480, fps: float = 30.0) -> None:
        self.script = script
        self.width = width
        self.height = height
        self.interval = 1.0 / fps
        self._stopped = threading.Event()
        self._next_at = 0.0
        self._background = self._draw_background()

    def start(self) -> DemoCamera:
        self._next_at = time.monotonic()
        return self

    def read(self, timeout: float = 1.0) -> Frame | None:
        wait = self._next_at - time.monotonic()
        if wait > timeout:
            self._stopped.wait(timeout)
            return None
        if wait > 0 and self._stopped.wait(wait):
            return None
        if self._stopped.is_set():
            return None
        now = time.monotonic()
        self._next_at = max(self._next_at + self.interval, now)
        bgr = self._background.copy()
        _pose, image, _world = self.script.sample(now)
        if image is not None:
            self._draw_hand(bgr, image)
        return Frame(bgr, cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB), now)

    def stop(self) -> None:
        self._stopped.set()

    def _draw_background(self) -> np.ndarray:
        rows = np.linspace(0, 1, self.height, dtype=np.float32)[:, None]
        base = np.empty((self.height, self.width, 3), dtype=np.float32)
        base[..., 0] = 34 + 18 * rows  # BGR: a dim blue-grey wall, lighter towards the floor.
        base[..., 1] = 26 + 14 * rows
        base[..., 2] = 22 + 10 * rows
        frame = base.astype(np.uint8)
        for x in range(0, self.width, 40):
            cv2.line(frame, (x, 0), (x, self.height), (48, 40, 36), 1)
        for y in range(0, self.height, 40):
            cv2.line(frame, (0, y), (self.width, y), (48, 40, 36), 1)
        caption = "Demo camera - no webcam in use"
        (width, _), _ = cv2.getTextSize(caption, cv2.FONT_HERSHEY_SIMPLEX, 0.42, 1)
        # Bottom right, clear of the gesture label the web app draws in the bottom left.
        cv2.putText(
            frame, caption, (self.width - width - 14, self.height - 14),
            cv2.FONT_HERSHEY_SIMPLEX, 0.42, (120, 112, 104), 1, cv2.LINE_AA,
        )
        return frame

    def _draw_hand(self, frame: np.ndarray, image: np.ndarray) -> None:
        points = np.column_stack((image[:, 0] * self.width, image[:, 1] * self.height)).astype(np.int32)
        skin = (112, 138, 178)
        palm = points[[0, 1, 5, 9, 13, 17]]
        cv2.fillConvexPoly(frame, cv2.convexHull(palm), skin, cv2.LINE_AA)
        thickness = max(6, int(self.height * 0.026))
        for a, b in HAND_CONNECTIONS:
            cv2.line(frame, tuple(points[a]), tuple(points[b]), skin, thickness, cv2.LINE_AA)
        for point in points:
            cv2.circle(frame, tuple(point), thickness // 2, skin, -1, cv2.LINE_AA)


def demo_factories() -> tuple:
    """A (detector_factory, camera_factory) pair sharing one script, as RecognitionService expects."""
    script = DemoScript()
    return (lambda _detection, _filters: DemoDetector(script)), (lambda _capture: DemoCamera(script))
