"""Single-camera, recognition-only runtime built from the desktop app's pipeline."""

from __future__ import annotations

import copy
import logging
import threading
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

import cv2
import numpy as np

from backend.catalog import UNLOGGED_LABELS, label_info
from backend.schemas import LandmarkPayload, RecognitionEvent
from config import AppConfig
from gesture_control.capture import CameraStream
from gesture_control.custom_gestures import CustomMatcher, apply_custom_match
from gesture_control.detection import HandData, HandDetector
from gesture_control.profile import POSE_BUILTINS, Profile
from gesture_control.recognizer import Gesture, GestureReading, GestureRecognizer
from gesture_control.stability import SWIPE_LEFT, SWIPE_RIGHT, GestureStabilizer, SwipeDetector

log = logging.getLogger(__name__)
# 20 pictures a second: slower than this, the picture visibly trails the tracking overlay drawn over it.
_PREVIEW_INTERVAL_S = 0.05
# With no hand in view, one "nothing here" event every so often is enough; a hand is reported every frame.
_IDLE_EVENT_INTERVAL_S = 0.5
_METRICS_INTERVAL_S = 0.5
_STATUS_PUSH_INTERVAL_S = 1.0
_SESSION_SAVE_INTERVAL_S = 15.0
SOURCES = ("camera", "demo")
DetectorFactory = Callable[[Any, Any], HandDetector]
CameraFactory = Callable[[Any], CameraStream]


class RecognitionBusyError(RuntimeError):
    """Raised when another authenticated user owns the single camera pipeline."""


def _noop(*_args: Any) -> None:
    return None


@dataclass
class RecognitionHooks:
    """Called from the recognition thread. Exceptions are logged and never stop recognition."""

    session_started: Callable[[str, str, str, str], str | None] = lambda *_args: None
    session_saved: Callable[[str, dict[str, Any]], None] = _noop
    session_ended: Callable[[str, dict[str, Any], str, str | None], None] = _noop
    gesture: Callable[[str, dict[str, Any]], None] = _noop
    status_changed: Callable[[], None] = _noop


@dataclass
class _Metrics:
    started: float = field(default_factory=time.monotonic)
    frames: int = 0
    processed: int = 0
    hand_frames: int = 0
    gestures: int = 0
    latency_total_ms: float = 0.0
    frame_times: deque[float] = field(default_factory=lambda: deque(maxlen=90))
    latencies: deque[float] = field(default_factory=lambda: deque(maxlen=240))
    hands: deque[bool] = field(default_factory=lambda: deque(maxlen=90))

    def snapshot(self, now: float) -> dict[str, Any]:
        uptime = max(now - self.started, 0.0)
        times = self.frame_times
        fps = (len(times) - 1) / (times[-1] - times[0]) if len(times) > 1 and times[-1] > times[0] else 0.0
        latencies = np.asarray(self.latencies) if self.latencies else None
        return {
            "fps": round(fps, 1),
            "latency_ms": round(float(np.percentile(latencies, 50)), 1) if latencies is not None else None,
            "latency_p95_ms": round(float(np.percentile(latencies, 95)), 1) if latencies is not None else None,
            "hand_rate": round(sum(self.hands) / len(self.hands), 3) if self.hands else 0.0,
            "frames": self.frames,
            "processed_frames": self.processed,
            "hand_frames": self.hand_frames,
            "gestures": self.gestures,
            "uptime_s": round(uptime, 1),
            "avg_fps": round(self.frames / uptime, 1) if uptime > 1 else None,
            "avg_latency_ms": round(self.latency_total_ms / self.processed, 1) if self.processed else None,
        }


class RecognitionService:
    def __init__(
        self,
        config: AppConfig,
        profile_id: str,
        profile_name: str,
        profile: Profile,
        on_event: Callable[[dict[str, Any]], None],
        detector_factory: DetectorFactory = HandDetector,
        camera_factory: CameraFactory = CameraStream,
        demo_factories: Callable[[], tuple[DetectorFactory, CameraFactory]] | None = None,
        hooks: RecognitionHooks | None = None,
    ) -> None:
        self.config = config
        self._profile_id = profile_id
        self._profile_name = profile_name
        self._profile = copy.deepcopy(profile)
        self._on_event = on_event
        self._detector_factory = detector_factory
        self._camera_factory = camera_factory
        self._demo_factories = demo_factories
        self.hooks = hooks or RecognitionHooks()
        self._lock = threading.RLock()
        self._stop = threading.Event()
        self._stop_reason = "stopped"
        self._thread: threading.Thread | None = None
        self._pending_profile: tuple[str, str, Profile] | None = None
        self._owner_user_id: str | None = None
        self._state = "stopped"
        self._camera_state = "stopped"
        self._source = "camera"
        self._session_id: str | None = None
        self._started_at: str | None = None
        self._error: str | None = None
        self._last_frame_at: str | None = None
        self._last_frame_monotonic: float | None = None
        self._started_monotonic = 0.0
        self._latest_event: dict[str, Any] | None = None
        self._metrics: dict[str, Any] | None = None
        self._sequence = 0
        self._preview_jpeg: bytes | None = None
        self._preview_sequence = 0
        self._last_preview_at = 0.0
        self._ready_gestures: dict[str, str] = {}
        self._builtin_poses: dict[str, str] = {}
        self._custom_matcher = CustomMatcher([])

    @property
    def owner_user_id(self) -> str | None:
        with self._lock:
            return self._owner_user_id

    @property
    def is_active(self) -> bool:
        with self._lock:
            return self._thread is not None and self._thread.is_alive()

    def start(
        self,
        user_id: str | None = None,
        profile_id: str | None = None,
        profile_name: str | None = None,
        profile: Profile | None = None,
        source: str = "camera",
    ) -> dict[str, Any]:
        if source not in SOURCES:
            raise ValueError(f"Unknown camera source '{source}'.")
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                if user_id != self._owner_user_id:
                    raise RecognitionBusyError("The camera is already in use by another signed-in user.")
                if profile is not None:
                    if profile_id is None or profile_name is None:
                        raise ValueError("A profile id and name are required with a recognition profile.")
                    self._profile_id = profile_id
                    self._profile_name = profile_name
                    self._profile = copy.deepcopy(profile)
                    self._pending_profile = (profile_id, profile_name, copy.deepcopy(profile))
                return self.status()
            if profile is not None:
                if profile_id is None or profile_name is None:
                    raise ValueError("A profile id and name are required with a recognition profile.")
                self._profile_id = profile_id
                self._profile_name = profile_name
                self._profile = copy.deepcopy(profile)
                self._pending_profile = None
            self._owner_user_id = user_id
            self._stop = threading.Event()
            self._stop_reason = "stopped"
            self._error = None
            self._state = "starting"
            self._camera_state = "starting"
            self._source = source
            self._session_id = None
            self._started_at = datetime.now(timezone.utc).isoformat()
            self._last_frame_at = None
            self._last_frame_monotonic = None
            # A new owner must never see the previous owner's last hand.
            self._latest_event = None
            self._metrics = None
            self._preview_jpeg = None
            self._preview_sequence = 0
            self._last_preview_at = 0.0
            if source == "demo" and self._demo_factories is not None:
                detector_factory, camera_factory = self._demo_factories()
            else:
                detector_factory, camera_factory = self._detector_factory, self._camera_factory
            self._thread = threading.Thread(
                target=self._run, args=(detector_factory, camera_factory), name="owlnyx-recognition", daemon=True
            )
            self._thread.start()
            status = self.status()
        self._call(self.hooks.status_changed)
        return status

    def stop(self, timeout: float = 5.0, reason: str = "stopped") -> dict[str, Any]:
        with self._lock:
            thread = self._thread
            if thread is None or not thread.is_alive():
                if self._state != "error":
                    self._state = "stopped"
                    self._camera_state = "stopped"
                return self.status()
            self._state = "stopping"
            self._stop_reason = reason
            self._stop.set()
        self._call(self.hooks.status_changed)
        thread.join(timeout)
        return self.status()

    def set_profile(self, profile_id: str, name: str, profile: Profile) -> None:
        with self._lock:
            profile_copy = copy.deepcopy(profile)
            self._profile_id = profile_id
            self._profile_name = name
            self._profile = profile_copy
            self._pending_profile = (profile_id, name, copy.deepcopy(profile_copy))
            if self._thread is None or not self._thread.is_alive():
                self._pending_profile = None

    def status(self) -> dict[str, Any]:
        with self._lock:
            active = self._state in {"starting", "running", "stopping"}
            return {
                "state": self._state,
                "active_profile_id": self._profile_id,
                "active_profile_name": self._profile_name,
                "latest_event": copy.deepcopy(self._latest_event),
                "error": self._error,
                "source": self._source if active else None,
                "session_id": self._session_id if active else None,
                "started_at": self._started_at if active else None,
                "metrics": copy.deepcopy(self._metrics) if active else None,
            }

    def camera_status(self) -> dict[str, Any]:
        with self._lock:
            camera_state = self._camera_state
            camera_error = self._error if camera_state == "error" else None
            if (
                camera_state == "connected"
                and time.monotonic()
                - (self._last_frame_monotonic if self._last_frame_monotonic is not None else self._started_monotonic)
                > 3.0
            ):
                camera_state = "disconnected"
                camera_error = "No camera frame has been received in the last 3 seconds."
            return {
                "state": camera_state,
                "camera_index": self.config.capture.camera_index,
                "source": self._source if camera_state != "stopped" else None,
                "last_frame_at": self._last_frame_at,
                "error": camera_error,
            }

    def preview_frame(self) -> tuple[int, bytes] | None:
        with self._lock:
            if self._preview_jpeg is None:
                return None
            return self._preview_sequence, self._preview_jpeg

    def _call(self, hook: Callable[..., Any], *args: Any) -> Any:
        try:
            return hook(*args)
        except Exception:
            log.exception("A recognition hook failed")
            return None

    def _run(self, detector_factory: DetectorFactory, camera_factory: CameraFactory) -> None:
        detector: HandDetector | None = None
        camera: CameraStream | None = None
        failed = False
        metrics = _Metrics()
        session_id: str | None = None
        owner = self._owner_user_id
        try:
            detector = detector_factory(self.config.detection, self.config.filters)
            camera = camera_factory(self.config.capture).start()
            with self._lock:
                if not self._stop.is_set():
                    self._state = "running"
                    self._camera_state = "connected"
                self._started_monotonic = time.monotonic()
                profile_id, profile_name, source = self._profile_id, self._profile_name, self._source
            metrics = _Metrics()
            if owner is not None and not self._stop.is_set():
                session_id = self._call(self.hooks.session_started, owner, profile_id, profile_name, source)
                with self._lock:
                    self._session_id = session_id
            self._call(self.hooks.status_changed)
            recognizer = GestureRecognizer(self.config.recognizer)
            stability_config = copy.deepcopy(self.config.stability)
            stabilizer = GestureStabilizer(stability_config)
            swipe = SwipeDetector(self.config.swipe)
            active_profile = copy.deepcopy(self._profile)
            self.config.swipe.min_distance = active_profile.general.swipe_distance
            self._prepare_profile(active_profile, stabilizer)
            frame_count = 0
            last_hand_at = float("-inf")
            filters_cleared = True
            last_idle_event = float("-inf")
            hand_was_visible = False
            next_metrics = next_push = time.monotonic()
            next_save = time.monotonic() + _SESSION_SAVE_INTERVAL_S

            while not self._stop.is_set():
                frame = camera.read(timeout=0.25)
                now = time.monotonic()
                if now >= next_metrics:
                    next_metrics = now + _METRICS_INTERVAL_S
                    snapshot = metrics.snapshot(now)
                    with self._lock:
                        self._metrics = snapshot
                    if now >= next_push:
                        next_push = now + _STATUS_PUSH_INTERVAL_S
                        self._call(self.hooks.status_changed)
                    if session_id is not None and now >= next_save:
                        next_save = now + _SESSION_SAVE_INTERVAL_S
                        self._call(self.hooks.session_saved, session_id, snapshot)
                if frame is None:
                    continue
                frame_count += 1
                metrics.frames += 1
                metrics.frame_times.append(frame.timestamp)
                wall_time = datetime.now(timezone.utc).isoformat()
                with self._lock:
                    self._last_frame_at = wall_time
                    self._last_frame_monotonic = now
                    if self._camera_state != "connected" and not self._stop.is_set():
                        self._camera_state = "connected"
                if frame.timestamp - self._last_preview_at >= _PREVIEW_INTERVAL_S:
                    self._last_preview_at = frame.timestamp
                    encoded, jpeg = cv2.imencode(".jpg", frame.bgr, [cv2.IMWRITE_JPEG_QUALITY, 80])
                    if encoded:
                        with self._lock:
                            self._preview_sequence += 1
                            self._preview_jpeg = jpeg.tobytes()
                    else:
                        log.warning("Could not encode a camera preview frame.")
                pending = self._take_pending_profile()
                if pending is not None:
                    with self._lock:
                        self._profile_id, self._profile_name, active_profile = pending
                        self._profile = copy.deepcopy(active_profile)
                    self.config.swipe.min_distance = active_profile.general.swipe_distance
                    self._prepare_profile(active_profile, stabilizer)
                    recognizer.reset()
                    swipe.reset()
                    filters_cleared = True
                    last_hand_at = float("-inf")

                if frame_count % max(self.config.detection.detect_every_n, 1):
                    continue
                started = time.perf_counter()
                hand = detector.detect(frame.rgb, frame.timestamp)
                latency_ms = (time.perf_counter() - started) * 1000.0
                metrics.processed += 1
                metrics.latency_total_ms += latency_ms
                metrics.latencies.append(latency_ms)
                metrics.hands.append(hand is not None)
                if hand is not None:
                    metrics.hand_frames += 1
                    hand_was_visible = True
                    last_hand_at = frame.timestamp
                    filters_cleared = False
                    reading = recognizer.recognize(hand.world, hand.raw_image, hand.aspect)
                    self._apply_custom_matching(reading, hand, active_profile)
                    label = reading.custom or reading.gesture
                    changed = stabilizer.update(label)
                    swipe_label = self._recognize_swipe(reading, frame.timestamp, swipe, active_profile)
                    stable = self._stable_label(stabilizer.stable)
                    if changed and stable is not None and self._should_log(stable, active_profile):
                        self._fire(stable, hand, wall_time, active_profile, metrics)
                    if swipe_label is not None:
                        self._fire(swipe_label, hand, wall_time, active_profile, metrics)
                    event_label = swipe_label if swipe_label is not None else stable
                    candidate = self._stable_label(stabilizer.candidate)
                    self._publish(
                        hand,
                        event_label,
                        wall_time,
                        candidate if candidate != stable else None,
                        stabilizer.progress if candidate != stable else (1.0 if stable else 0.0),
                    )
                else:
                    if not filters_cleared and frame.timestamp - last_hand_at > self.config.stability.hand_lost_grace_s:
                        detector.reset_filters()
                        recognizer.reset()
                        stabilizer.reset()
                        swipe.reset()
                        filters_cleared = True
                    if hand_was_visible or now - last_idle_event >= _IDLE_EVENT_INTERVAL_S:
                        hand_was_visible = False
                        last_idle_event = now
                        self._publish(None, None, wall_time, None, 0.0)
        except Exception as exc:
            failed = True
            log.exception("Recognition service stopped")
            with self._lock:
                self._state = "error"
                self._camera_state = "error"
                self._error = str(exc)
        finally:
            cleanup_errors: list[str] = []
            if camera is not None:
                try:
                    camera.stop()
                except Exception as exc:
                    cleanup_errors.append(f"Could not release the camera: {exc}")
                    log.exception("Could not release the camera")
            if detector is not None:
                try:
                    detector.close()
                except Exception as exc:
                    cleanup_errors.append(f"Could not close the hand detector: {exc}")
                    log.exception("Could not close the hand detector")
            final_metrics = metrics.snapshot(time.monotonic())
            with self._lock:
                if cleanup_errors:
                    self._state = "error"
                    self._camera_state = "error"
                    self._error = "; ".join(cleanup_errors)
                elif not failed:
                    self._state = "stopped"
                    self._camera_state = "stopped"
                self._preview_jpeg = None
                self._metrics = None
                self._session_id = None
                self._thread = None
                error = self._error if self._state == "error" else None
                reason = "error" if error else self._stop_reason
            if session_id is not None:
                self._call(self.hooks.session_ended, session_id, final_metrics, reason, error)
            self._call(self.hooks.status_changed)

    def _take_pending_profile(self) -> tuple[str, str, Profile] | None:
        with self._lock:
            pending, self._pending_profile = self._pending_profile, None
            return pending

    def _prepare_profile(self, profile: Profile, stabilizer: GestureStabilizer) -> None:
        holds = profile.hold_frames()
        # The backend labels ready-made poses "pose:<id>", so their hold times are listed under that name too.
        holds.update({f"pose:{pose}": profile.bindings[key].hold_frames for key, pose in POSE_BUILTINS.items()})
        stabilizer.cfg.hold_frames = holds
        stabilizer.reset()
        self._ready_gestures = {item.pose_id: item.id for item in profile.custom if item.enabled and item.pose_id}
        self._custom_matcher = CustomMatcher(
            [(item.id, item.template, item.threshold) for item in profile.custom if item.enabled and not item.pose_id]
        )
        self._builtin_poses = {
            pose: f"pose:{pose}"
            for key, pose in POSE_BUILTINS.items()
            if profile.bindings[key].enabled
        }

    def _apply_custom_matching(self, reading: GestureReading, hand: HandData, profile: Profile) -> None:
        if reading.gesture is not Gesture.NONE and profile.builtin_enabled(reading.gesture.value):
            return
        apply_custom_match(
            reading,
            hand.world,
            hand.raw_image,
            hand.aspect,
            self.config.recognizer.fist_thumb_max_ratio,
            self._ready_gestures,
            self._custom_matcher,
            self._builtin_poses,
        )

    def _recognize_swipe(
        self,
        reading: GestureReading,
        timestamp: float,
        swipe: SwipeDetector,
        profile: Profile,
    ) -> str | None:
        direction = swipe.update(
            timestamp,
            reading.palm_center[0],
            reading.palm_center[1],
            reading.gesture is Gesture.OPEN_PALM,
        )
        if direction == SWIPE_RIGHT and profile.bindings["swipe_right"].enabled:
            return "SWIPE_RIGHT"
        if direction == SWIPE_LEFT and profile.bindings["swipe_left"].enabled:
            return "SWIPE_LEFT"
        return None

    @staticmethod
    def _should_log(label: str, profile: Profile) -> bool:
        """Whether a newly held label is a gesture someone made on purpose and that is switched on."""
        if label in UNLOGGED_LABELS:
            return False
        if label in Gesture._value2member_map_:
            return profile.builtin_enabled(label)
        return True  # Custom gestures and ready-made poses are only matched when they are enabled.

    def _fire(self, label: str, hand: HandData, timestamp: str, profile: Profile, metrics: _Metrics) -> None:
        metrics.gestures += 1
        name, kind = label_info(label, profile)
        with self._lock:
            owner, session_id, profile_id = self._owner_user_id, self._session_id, self._profile_id
        event = {
            "type": "gesture",
            "gesture_id": label,
            "name": name,
            "kind": kind,
            "timestamp": timestamp,
            "handedness": hand.handedness,
            "confidence": round(float(hand.score), 3),
            "session_id": session_id,
            "profile_id": profile_id,
        }
        if owner is not None:
            self._call(self.hooks.gesture, owner, event)

    @staticmethod
    def _stable_label(label: Gesture | str) -> str | None:
        if label is Gesture.NONE or label == Gesture.NONE:
            return None
        return str(getattr(label, "value", label))

    def _publish(
        self,
        hand: HandData | None,
        label: str | None,
        timestamp: str,
        candidate: str | None,
        progress: float,
    ) -> None:
        self._sequence += 1
        payload: dict[str, Any] = {
            "sequence": self._sequence,
            "gesture_label": label,
            "detected": hand is not None,
            "timestamp": timestamp,
            "candidate_label": candidate,
            "hold_progress": round(float(progress), 3),
        }
        if hand is not None:
            payload.update(
                {
                    "landmarks": LandmarkPayload(
                        image=hand.raw_image.tolist(),
                        world=hand.world.tolist(),
                        aspect=hand.aspect,
                    ).model_dump(),
                    "handedness": hand.handedness,
                    "confidence": float(hand.score),
                }
            )
        event = RecognitionEvent(**payload).model_dump()
        for optional_field in ("landmarks", "handedness", "confidence"):
            if event[optional_field] is None:
                del event[optional_field]
        with self._lock:
            self._latest_event = event
        try:
            self._on_event(event)
        except Exception:
            log.exception("Could not publish a recognition event")
