"""Authenticated FastAPI application for recognition-only Owlnyx workflows."""

from __future__ import annotations

import copy
import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.auth import AuthStore
from backend.context import APP_VERSION, AppContext, EventHub
from backend.database import Database
from backend.demo import demo_factories
from backend.history import HistoryStore
from backend.profiles import PROFILE_DIR, ProfileStore
from backend.ratelimit import AuthLimits
from backend.recognition import RecognitionHooks, RecognitionService
from backend.routes import auth, desktop_auth, history, profiles, recognition
from backend.settings import BackendSettings
from config import AppConfig, load_config
from gesture_control.profile import Profile

__all__ = ["EventHub", "create_app", "app"]
log = logging.getLogger(__name__)
_MUTATING_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
_SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "X-Frame-Options": "DENY",
}


def _history_hooks(history_store: HistoryStore, hub: EventHub, service_ref: list[RecognitionService]) -> RecognitionHooks:
    def session_started(user_id: str, profile_id: str, profile_name: str, source: str) -> str:
        return history_store.start_session(user_id, profile_id, profile_name, source)

    def session_saved(session_id: str, metrics: dict[str, Any]) -> None:
        history_store.update_session(session_id, metrics)

    def session_ended(session_id: str, metrics: dict[str, Any], reason: str, error: str | None) -> None:
        history_store.update_session(session_id, metrics, ended=True, end_reason=reason, error=error)

    def gesture(user_id: str, event: dict[str, Any]) -> None:
        event["id"] = history_store.record_gesture(user_id, event)
        hub.publish(user_id, event)

    def status_changed() -> None:
        service = service_ref[0]
        owner = service.owner_user_id
        if owner is None:
            return
        status = service.status()
        status.pop("latest_event", None)
        hub.publish(owner, {"type": "status", "recognition": status, "camera": service.camera_status()})

    return RecognitionHooks(session_started, session_saved, session_ended, gesture, status_changed)


def create_app(
    profile_directory: Path = PROFILE_DIR,
    config: AppConfig | None = None,
    detector_factory=None,
    camera_factory=None,
    database_path: Path | None = None,
    settings: BackendSettings | None = None,
) -> FastAPI:
    settings = settings or BackendSettings.from_environment()
    if database_path is None and profile_directory != PROFILE_DIR:
        database_path = profile_directory / "owlnyx.sqlite3"
    database = Database(database_path)
    store = ProfileStore(profile_directory, database)
    history_store = HistoryStore(database)
    hub = EventHub()
    service_config = copy.deepcopy(config) if config is not None else load_config()
    service_kwargs: dict[str, Any] = {}
    if detector_factory is not None:
        service_kwargs["detector_factory"] = detector_factory
    if camera_factory is not None:
        service_kwargs["camera_factory"] = camera_factory
    service_ref: list[RecognitionService] = []

    def publish_event(event: dict[str, Any]) -> None:
        hub.publish(service.owner_user_id, event)

    service = RecognitionService(
        service_config,
        "",
        "",
        Profile(),
        publish_event,
        demo_factories=demo_factories,
        hooks=_history_hooks(history_store, hub, service_ref),
        **service_kwargs,
    )
    service_ref.append(service)
    ctx = AppContext(
        settings=settings,
        database=database,
        auth=AuthStore(database),
        profiles=store,
        history=history_store,
        hub=hub,
        service=service,
        config=service_config,
        limits=AuthLimits(),
    )

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        interrupted = history_store.close_interrupted()
        if interrupted:
            log.info("Closed %d recognition sessions left open by an earlier run", interrupted)
        history_store.prune(settings.history_days)
        try:
            yield
        finally:
            service.stop(reason="shutdown")

    app = FastAPI(
        title="Owlnyx Backend",
        version=APP_VERSION,
        description="Recognition-only API: it reports hand gestures and stores preferences, and never controls "
        "the computer.",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.allowed_origins),
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type"],
        expose_headers=["Content-Disposition", "Retry-After"],
    )
    app.state.ctx = ctx
    # Kept for callers and tests that reach in for these directly.
    app.state.database = database
    app.state.auth_store = ctx.auth
    app.state.profile_store = store
    app.state.history_store = history_store
    app.state.recognition_service = service
    app.state.event_hub = hub
    app.state.allowed_origins = settings.allowed_origins

    @app.middleware("http")
    async def check_origin_and_secure_headers(request: Request, call_next):
        origin = request.headers.get("origin")
        if request.method in _MUTATING_METHODS and origin and origin.rstrip("/") not in settings.allowed_origins:
            return JSONResponse(status_code=403, content={"detail": "Request origin is not allowed."})
        response = await call_next(request)
        for header, value in _SECURITY_HEADERS.items():
            response.headers.setdefault(header, value)
        if request.url.path.startswith("/api/") and "cache-control" not in response.headers:
            response.headers["Cache-Control"] = "no-store"
        return response

    for module in (auth, desktop_auth, recognition, profiles, history):
        app.include_router(module.router)
    return app


app = create_app()
