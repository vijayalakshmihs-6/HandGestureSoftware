"""Accounts, sign-in and signed-in devices."""

from __future__ import annotations

import re
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, Response

from backend.auth import AccountAlreadyExists, AuthenticatedUser, InvalidCredentials, SessionNotFound
from backend.context import SESSION_COOKIE, AppContext, client_key, current_user, get_ctx
from backend.ratelimit import RateLimited
from backend.schemas import (
    AccountDeleteRequest,
    AccountUpdateRequest,
    AuthUserResponse,
    LoginRequest,
    PasswordChangeRequest,
    RegisterRequest,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])
_EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def user_response(user: AuthenticatedUser) -> dict[str, str]:
    return AuthUserResponse(
        id=user.id,
        email=user.email,
        name=user.display_name,
        created_at=user.created_at,
    ).model_dump()


def _too_many(exc: RateLimited) -> HTTPException:
    return HTTPException(status_code=429, detail=str(exc), headers={"Retry-After": str(exc.retry_after_s)})


def _user_agent(request: Request) -> str:
    return request.headers.get("user-agent", "")


@router.post("/register", status_code=201)
def register(
    body: RegisterRequest, request: Request, response: Response, ctx: AppContext = Depends(get_ctx)
) -> dict[str, Any]:
    email = body.email.strip().casefold()
    name = body.name.strip()
    if not _EMAIL_PATTERN.fullmatch(email):
        raise HTTPException(status_code=422, detail="Enter a valid email address.")
    if not name:
        raise HTTPException(status_code=422, detail="Name cannot be blank.")
    client = client_key(request)
    try:
        ctx.limits.check_registration(client)
    except RateLimited as exc:
        raise _too_many(exc) from exc
    try:
        user = ctx.auth.register(email, name, body.password)
    except AccountAlreadyExists as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    ctx.limits.registered(client)
    ctx.profiles.ensure_default(user.id)
    token, _ = ctx.auth.create_session(user.id, _user_agent(request))
    ctx.set_session_cookie(response, token)
    return {"user": user_response(user)}


@router.post("/login")
def login(
    body: LoginRequest, request: Request, response: Response, ctx: AppContext = Depends(get_ctx)
) -> dict[str, Any]:
    client = client_key(request)
    try:
        ctx.limits.check_login(body.email, client)
    except RateLimited as exc:
        raise _too_many(exc) from exc
    try:
        user = ctx.auth.login(body.email, body.password)
    except InvalidCredentials as exc:
        ctx.limits.login_failed(body.email, client)
        raise HTTPException(status_code=401, detail=str(exc)) from exc
    ctx.limits.login_succeeded(body.email)
    ctx.profiles.ensure_default(user.id)
    token, _ = ctx.auth.create_session(user.id, _user_agent(request))
    ctx.set_session_cookie(response, token)
    return {"user": user_response(user)}


@router.get("/me")
def who_am_i(user: AuthenticatedUser = Depends(current_user)) -> dict[str, Any]:
    return {"user": user_response(user)}


@router.patch("/me")
def update_account(
    body: AccountUpdateRequest,
    user: AuthenticatedUser = Depends(current_user),
    ctx: AppContext = Depends(get_ctx),
) -> dict[str, Any]:
    if not body.name.strip():
        raise HTTPException(status_code=422, detail="Name cannot be blank.")
    return {"user": user_response(ctx.auth.update_name(user.id, body.name))}


@router.delete("/me", status_code=204)
def delete_account(
    body: AccountDeleteRequest,
    request: Request,
    response: Response,
    user: AuthenticatedUser = Depends(current_user),
    ctx: AppContext = Depends(get_ctx),
) -> Response:
    client = client_key(request)
    try:
        ctx.limits.check_login(user.email, client)
    except RateLimited as exc:
        raise _too_many(exc) from exc
    if ctx.service.owner_user_id == user.id:
        ctx.service.stop(reason="account_deleted")
    try:
        ctx.auth.delete_account(user.id, body.password)
    except InvalidCredentials as exc:
        ctx.limits.login_failed(user.email, client)
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    ctx.clear_session_cookie(response)
    response.status_code = 204
    return response


@router.post("/password")
def change_password(
    body: PasswordChangeRequest,
    request: Request,
    user: AuthenticatedUser = Depends(current_user),
    ctx: AppContext = Depends(get_ctx),
) -> dict[str, int]:
    client = client_key(request)
    try:
        ctx.limits.check_login(user.email, client)
    except RateLimited as exc:
        raise _too_many(exc) from exc
    if body.new_password == body.current_password:
        raise HTTPException(status_code=422, detail="Choose a password that is different from your current one.")
    try:
        signed_out = ctx.auth.change_password(user.id, body.current_password, body.new_password, user.session_id)
    except InvalidCredentials as exc:
        ctx.limits.login_failed(user.email, client)
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    return {"signed_out_sessions": signed_out}


@router.get("/sessions")
def list_sessions(
    user: AuthenticatedUser = Depends(current_user), ctx: AppContext = Depends(get_ctx)
) -> list[dict[str, Any]]:
    return ctx.auth.list_sessions(user.id, user.session_id)


@router.post("/sessions/revoke-others")
def revoke_other_sessions(
    user: AuthenticatedUser = Depends(current_user), ctx: AppContext = Depends(get_ctx)
) -> dict[str, int]:
    return {"signed_out_sessions": ctx.auth.revoke_other_sessions(user.id, user.session_id)}


@router.delete("/sessions/{session_id}", status_code=204)
def revoke_session(
    session_id: str, user: AuthenticatedUser = Depends(current_user), ctx: AppContext = Depends(get_ctx)
) -> Response:
    if session_id == user.session_id:
        raise HTTPException(status_code=409, detail="To end this session, sign out instead.")
    try:
        ctx.auth.revoke_session_id(user.id, session_id)
    except SessionNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return Response(status_code=204)


@router.post("/logout", status_code=204)
def logout(request: Request, response: Response, ctx: AppContext = Depends(get_ctx)) -> Response:
    token = request.cookies.get(SESSION_COOKIE)
    user = ctx.auth.user_for_session(token)
    if user is not None and ctx.service.owner_user_id == user.id:
        ctx.service.stop(reason="signed_out")
    ctx.auth.revoke_session(token)
    ctx.clear_session_cookie(response)
    response.status_code = 204
    return response
