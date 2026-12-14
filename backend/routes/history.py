"""Recognized-gesture activity, recognition sessions and usage statistics."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query

from backend.auth import AuthenticatedUser
from backend.context import AppContext, current_user, get_ctx

router = APIRouter(prefix="/api", tags=["history"])


@router.get("/activity")
def activity(
    limit: int = Query(50, ge=1, le=200),
    before: int | None = Query(None, ge=1),
    user: AuthenticatedUser = Depends(current_user),
    ctx: AppContext = Depends(get_ctx),
) -> list[dict[str, Any]]:
    return ctx.history.activity(user.id, limit, before)


@router.delete("/activity")
def clear_activity(user: AuthenticatedUser = Depends(current_user), ctx: AppContext = Depends(get_ctx)) -> dict:
    return {"deleted": ctx.history.clear(user.id)}


@router.get("/recognition/sessions")
def sessions(
    limit: int = Query(20, ge=1, le=100),
    user: AuthenticatedUser = Depends(current_user),
    ctx: AppContext = Depends(get_ctx),
) -> list[dict[str, Any]]:
    return ctx.history.sessions(user.id, limit)


@router.get("/stats/summary")
def summary(
    days: int = Query(14, ge=1, le=365),
    utc_offset_minutes: int = Query(0, ge=-14 * 60, le=14 * 60),
    user: AuthenticatedUser = Depends(current_user),
    ctx: AppContext = Depends(get_ctx),
) -> dict[str, Any]:
    result = ctx.history.summary(user.id, days, utc_offset_minutes)
    result["retention_days"] = ctx.settings.history_days
    return result
