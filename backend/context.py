"""Shared state and request dependencies for the API routes."""

from __future__ import annotations

import asyncio
import logging
from collections import deque
from dataclasses import dataclass
from typing import Any

from fastapi import HTTPException, Request, Response
from starlette.requests import HTTPConnection

from backend.auth import SESSION_DAYS, AuthenticatedUser, AuthStore
from backend.database import Database
from backend.history import HistoryStore
from backend.profiles import ProfileStore, StoredProfile
from backend.ratelimit import AuthLimits
from backend.recognition import RecognitionService
from backend.settings import BackendSettings
from config import AppConfig

log = logging.getLogger(__name__)
SESSION_COOKIE = "owlnyx_session"
APP_VERSION = "2.1.0"


class Subscription:
    """One WebSocket client's outbox.

    Per-frame recognition events go in a short buffer that drops the oldest when a client falls behind. Everything
    else (status changes, recognized gestures) has its own lane, so a burst of frames can never push one out.
    """

    def __init__(self) -> None:
        self._frames: deque[dict[str, Any]] = deque(maxlen=32)
        self._messages: deque[dict[str, Any]] = deque(maxlen=256)
        self._ready = asyncio.Event()

    def put_nowait(self, message: dict[str, Any]) -> None:
        (self._frames if message.get("type") == "recognition" else self._messages).append(message)
        self._ready.set()

    def empty(self) -> bool:
        return not self._messages and not self._frames

    def get_nowait(self) -> dict[str, Any]:
        if self._messages:
            return self._messages.popleft()
        if self._frames:
            return self._frames.popleft()
        raise asyncio.QueueEmpty

    async def get(self) -> dict[str, Any]:
        while self.empty():
            self._ready.clear()
            await self._ready.wait()
        return self.get_nowait()


class EventHub:
    """Fan out recognition messages only to WebSocket clients of the camera owner."""

    def __init__(self) -> None:
        self._loop: asyncio.AbstractEventLoop | None = None
        self._queues: dict[Subscription, str] = {}

    def subscribe(self, user_id: str) -> Subscription:
        self._loop = asyncio.get_running_loop()
        queue = Subscription()
        self._queues[queue] = user_id
        return queue

    def unsubscribe(self, queue: Subscription) -> None:
        self._queues.pop(queue, None)

    def publish(self, user_id: str | None, event: dict[str, Any]) -> None:
        loop = self._loop
        if user_id is None or loop is None or loop.is_closed():
            return
        try:
            loop.call_soon_threadsafe(self._publish_on_loop, user_id, event)
        except RuntimeError:
            # The loop closed between the check and the call, during shutdown. Nobody is listening any more.
            pass

    def _publish_on_loop(self, user_id: str, event: dict[str, Any]) -> None:
        for queue, subscriber_id in tuple(self._queues.items()):
            if subscriber_id == user_id:
                queue.put_nowait(event)


@dataclass
class AppContext:
    settings: BackendSettings
    database: Database
    auth: AuthStore
    profiles: ProfileStore
    history: HistoryStore
    hub: EventHub
    service: RecognitionService
    config: AppConfig
    limits: AuthLimits

    def set_session_cookie(self, response: Response, token: str) -> None:
        response.set_cookie(
            SESSION_COOKIE,
            token,
            max_age=SESSION_DAYS * 24 * 60 * 60,
            httponly=True,
            secure=self.settings.cookie_secure,
            samesite=self.settings.cookie_samesite,
            path="/",
        )

    def clear_session_cookie(self, response: Response) -> None:
        response.delete_cookie(
            SESSION_COOKIE,
            path="/",
            httponly=True,
            secure=self.settings.cookie_secure,
            samesite=self.settings.cookie_samesite,
        )

    def sync_profile_if_safe(self, stored: StoredProfile, user: AuthenticatedUser) -> None:
        """Give the running pipeline the new profile, unless another user owns the camera."""
        service_state = self.service.status()["state"]
        if self.service.owner_user_id == user.id or service_state not in {"starting", "running", "stopping"}:
            self.service.set_profile(stored.id, stored.name, stored.profile)

    def sync_if_active(self, stored: StoredProfile, user: AuthenticatedUser) -> None:
        if stored.id == self.profiles.active(user.id).id:
            self.sync_profile_if_safe(stored, user)

    def recognition_status(self, user: AuthenticatedUser, include_event: bool = True) -> dict[str, Any]:
        service = self.service
        owner = service.owner_user_id
        if owner not in {None, user.id}:
            active = self.profiles.active(user.id)
            return {
                "state": "busy" if service.is_active else "stopped",
                "active_profile_id": active.id,
                "active_profile_name": active.name,
                "latest_event": None,
                "error": None,
                "source": None,
                "session_id": None,
                "started_at": None,
                "metrics": None,
            }
        result = service.status()
        if owner is None:
            active = self.profiles.active(user.id)
            result.update(active_profile_id=active.id, active_profile_name=active.name, latest_event=None)
        if not include_event:
            result.pop("latest_event", None)
        return result

    def camera_status(self, user: AuthenticatedUser) -> dict[str, Any]:
        service = self.service
        if service.owner_user_id not in {None, user.id}:
            return {
                "state": "busy" if service.is_active else "stopped",
                "camera_index": self.config.capture.camera_index,
                "source": None,
                "last_frame_at": None,
                "error": None,
            }
        return service.camera_status()


def get_ctx(connection: HTTPConnection) -> AppContext:
    return connection.app.state.ctx


def current_user(request: Request) -> AuthenticatedUser:
    user = get_ctx(request).auth.user_for_session(request.cookies.get(SESSION_COOKIE))
    if user is None:
        raise HTTPException(status_code=401, detail="Sign in to continue.")
    return user


def client_key(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def unprocessable(exc: Exception) -> HTTPException:
    return HTTPException(status_code=422, detail=str(exc))
