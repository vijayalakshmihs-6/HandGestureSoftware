"""Desktop account registration with the desktop-specific password policy."""

from __future__ import annotations

import re
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, Response

from backend.auth import AccountAlreadyExists
from backend.context import AppContext, client_key, get_ctx
from backend.ratelimit import RateLimited
from backend.routes.auth import _too_many, _user_agent, user_response
from backend.schemas import DesktopRegisterRequest

router = APIRouter(prefix="/api/desktop/auth", tags=["desktop-auth"])
_EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


@router.post("/register", status_code=201)
def register(
    body: DesktopRegisterRequest,
    request: Request,
    response: Response,
    ctx: AppContext = Depends(get_ctx),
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
