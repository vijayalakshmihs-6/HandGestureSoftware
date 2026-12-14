"""The camera, the recognition worker and its live WebSocket."""

from __future__ import annotations

import asyncio
import time
from typing import Any

from fastapi import APIRouter, Body, Depends, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse

from backend.auth import AuthenticatedUser
from backend.context import APP_VERSION, SESSION_COOKIE, AppContext, current_user, get_ctx
from backend.recognition import RecognitionBusyError
from backend.schemas import RecognitionStartRequest

router = APIRouter(prefix="/api", tags=["recognition"])
_HEARTBEAT_S = 20.0


@router.get("/health")
def health(ctx: AppContext = Depends(get_ctx)) -> dict[str, Any]:
    return {
        "status": "ok",
        "version": APP_VERSION,
        "model_available": ctx.config.detection.model_path.exists(),
        "demo_camera": ctx.settings.demo_camera_default,
    }


@router.get("/camera/status")
def camera_status(user: AuthenticatedUser = Depends(current_user), ctx: AppContext = Depends(get_ctx)) -> dict:
    return ctx.camera_status(user)


@router.get("/camera/stream")
async def camera_stream(
    request: Request,
    user: AuthenticatedUser = Depends(current_user),
    ctx: AppContext = Depends(get_ctx),
) -> StreamingResponse:
    service = ctx.service
    if service.owner_user_id != user.id:
        raise HTTPException(status_code=409, detail="Start recognition to view the camera.")
    token = request.cookies.get(SESSION_COOKIE)

    async def frames():
        last_sequence = 0
        next_auth_check = 0.0
        while not await request.is_disconnected():
            now = time.monotonic()
            if now >= next_auth_check:
                stream_user = await run_in_threadpool(ctx.auth.user_for_session, token)
                if stream_user is None or stream_user.id != user.id:
                    return
                next_auth_check = now + 1.0
            if service.owner_user_id != user.id or service.status()["state"] in {"stopped", "error"}:
                return
            preview = service.preview_frame()
            if preview is not None and preview[0] > last_sequence:
                sequence, jpeg = preview
                yield (
                    b"--frame\r\n"
                    b"Content-Type: image/jpeg\r\n"
                    + f"Content-Length: {len(jpeg)}\r\n\r\n".encode("ascii")
                    + jpeg
                    + b"\r\n"
                )
                last_sequence = sequence
            await asyncio.sleep(0.02)

    return StreamingResponse(
        frames(),
        media_type="multipart/x-mixed-replace; boundary=frame",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )


@router.get("/recognition/status")
def recognition_status(user: AuthenticatedUser = Depends(current_user), ctx: AppContext = Depends(get_ctx)) -> dict:
    return ctx.recognition_status(user)


@router.post("/recognition/start")
def start_recognition(
    body: RecognitionStartRequest | None = Body(default=None),
    user: AuthenticatedUser = Depends(current_user),
    ctx: AppContext = Depends(get_ctx),
) -> dict[str, Any]:
    source = body.source if body is not None else ("demo" if ctx.settings.demo_camera_default else "camera")
    active = ctx.profiles.active(user.id)
    try:
        ctx.service.start(user.id, active.id, active.name, active.profile, source=source)
    except RecognitionBusyError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return ctx.recognition_status(user)


@router.post("/recognition/stop")
def stop_recognition(user: AuthenticatedUser = Depends(current_user), ctx: AppContext = Depends(get_ctx)) -> dict:
    service = ctx.service
    if service.owner_user_id not in {None, user.id} and service.is_active:
        raise HTTPException(status_code=409, detail="The camera is owned by another signed-in user.")
    if service.owner_user_id in {None, user.id}:
        service.stop()
    return ctx.recognition_status(user)


@router.websocket("/ws/recognition")
async def recognition_events(websocket: WebSocket) -> None:
    ctx: AppContext = websocket.app.state.ctx
    origin = websocket.headers.get("origin")
    if origin is not None and origin.rstrip("/") not in ctx.settings.allowed_origins:
        await websocket.close(code=1008)
        return
    token = websocket.cookies.get(SESSION_COOKIE)
    user = await run_in_threadpool(ctx.auth.user_for_session, token)
    if user is None:
        await websocket.close(code=4401, reason="Sign in to receive recognition events.")
        return
    await websocket.accept()
    queue = ctx.hub.subscribe(user.id)

    async def send_updates() -> None:
        status = await run_in_threadpool(ctx.recognition_status, user)
        camera = await run_in_threadpool(ctx.camera_status, user)
        latest = status.pop("latest_event", None)
        await websocket.send_json({"type": "status", "recognition": status, "camera": camera})
        if latest is not None:
            await websocket.send_json(latest)
        while True:
            try:
                message = await asyncio.wait_for(queue.get(), timeout=_HEARTBEAT_S)
            except asyncio.TimeoutError:  # Not the built-in TimeoutError on Python 3.10.
                # Also notices a session that was signed out elsewhere, or a changed password.
                if await run_in_threadpool(ctx.auth.user_for_session, token) is None:
                    await websocket.close(code=4401, reason="Your session has ended.")
                    return
                message = {"type": "ping"}
            await websocket.send_json(message)

    async def watch_for_close() -> None:
        while True:
            message = await websocket.receive()
            if message["type"] == "websocket.disconnect":
                return

    tasks = {asyncio.create_task(send_updates()), asyncio.create_task(watch_for_close())}
    try:
        done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for task in pending:
            task.cancel()
        for task in done:
            error = task.exception()
            if error is not None and not isinstance(error, (WebSocketDisconnect, RuntimeError)):
                raise error
    finally:
        for task in tasks:
            task.cancel()
        ctx.hub.unsubscribe(queue)
