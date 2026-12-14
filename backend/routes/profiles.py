"""Profiles, their gestures, gesture enrollment, mappings and settings."""

from __future__ import annotations

import json
import re
from typing import Any

import numpy as np
from fastapi import APIRouter, Depends, HTTPException, Response

from backend.auth import AuthenticatedUser
from backend.catalog import ENTRIES, gesture_rows, set_builtin_enabled
from backend.context import AppContext, current_user, get_ctx, unprocessable
from backend.mappings import ACTION_TYPES, MEDIA_ACTIONS
from backend.profiles import (
    ProfileConflictError,
    ProfileNotFoundError,
    ProfileStorageError,
    StoredProfile,
)
from backend.schemas import (
    ActionMappingRequest,
    EnrollmentRequest,
    GestureUpdateRequest,
    LandmarkPayload,
    ProfileCreateRequest,
    ProfileDuplicateRequest,
    ProfileImportRequest,
    ProfileSettingsRequest,
)
from gesture_control.custom_gestures import (
    MIN_SAMPLES,
    READY_POSES,
    RecordingError,
    build_outline,
    build_template,
    pose_features,
    ready_pose_of,
)
from gesture_control.profile import POSE_BUILTINS, CustomGesture, new_custom_id
from gesture_control.recognizer import Gesture, GestureRecognizer
from gesture_control.steps import SYSTEM_ACTIONS

router = APIRouter(prefix="/api", tags=["profiles"])
MAX_ENROLLMENT_SAMPLES = 300


def profile_response(stored: StoredProfile, active_id: str) -> dict[str, Any]:
    gestures = gesture_rows(stored.profile)
    return {
        "id": stored.id,
        "name": stored.name,
        "active": stored.id == active_id,
        "created_at": stored.created_at,
        "updated_at": stored.updated_at,
        "custom_count": sum(1 for gesture in gestures if gesture["kind"] == "custom"),
        "gestures": gestures,
    }


def _settings(stored: StoredProfile) -> dict[str, Any]:
    general = stored.profile.general
    return {
        "swipe_distance": general.swipe_distance,
        "show_preview": general.show_preview,
        "practice_mode": general.practice_mode,
    }


def _get(ctx: AppContext, profile_id: str, user: AuthenticatedUser) -> StoredProfile:
    try:
        return ctx.profiles.get(profile_id, user.id)
    except ProfileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ProfileStorageError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


def _save(ctx: AppContext, stored: StoredProfile, user: AuthenticatedUser) -> None:
    try:
        ctx.profiles.save(stored, user.id)
    except ProfileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ProfileConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise unprocessable(exc) from exc
    except ProfileStorageError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    ctx.sync_if_active(stored, user)


def _landmark_arrays(
    samples: list[LandmarkPayload],
    recognizer_config: Any,
) -> tuple[list[np.ndarray], list[Gesture], list[np.ndarray], list[str | None]]:
    recognizer = GestureRecognizer(recognizer_config)
    features: list[np.ndarray] = []
    labels: list[Gesture] = []
    outlines: list[np.ndarray] = []
    ready_poses: list[str | None] = []
    for index, sample in enumerate(samples):
        image = np.asarray(sample.image, dtype=np.float64)
        world = np.asarray(sample.world, dtype=np.float64)
        aspect = float(sample.aspect)
        if image.shape != (21, 3) or world.shape != (21, 3):
            raise ValueError(
                f"Sample {index + 1} must contain exactly 21 image and world landmarks with 3 coordinates each."
            )
        if not np.isfinite(image).all() or not np.isfinite(world).all() or not np.isfinite(aspect) or aspect <= 0:
            raise ValueError(f"Sample {index + 1} contains invalid coordinates or aspect ratio.")
        reading = recognizer.recognize(world, image, aspect)
        features.append(pose_features(reading, world, image, aspect))
        labels.append(reading.gesture)
        outlines.append(image[:, :2] * (aspect, 1.0))
        ready_poses.append(ready_pose_of(reading, world, image, aspect, recognizer.cfg.fist_thumb_max_ratio))
    return features, labels, outlines, ready_poses


@router.get("/actions")
def action_catalog(_user: AuthenticatedUser = Depends(current_user)) -> dict[str, Any]:
    """What a mapping can be set to, for building the editor."""
    return {
        "types": [
            {"id": key, "label": label, "field": field}
            for key, (label, field) in ACTION_TYPES.items()
            if key != "media"
        ],
        "system_actions": [{"id": key, "label": label} for key, label in SYSTEM_ACTIONS.items()],
        "media_actions": list(MEDIA_ACTIONS),
    }


@router.get("/gestures")
def registered_gestures(user: AuthenticatedUser = Depends(current_user), ctx: AppContext = Depends(get_ctx)) -> list:
    return gesture_rows(ctx.profiles.active(user.id).profile)


@router.get("/profiles")
def list_profiles(user: AuthenticatedUser = Depends(current_user), ctx: AppContext = Depends(get_ctx)) -> list:
    active_id = ctx.profiles.active(user.id).id
    return [profile_response(item, active_id) for item in ctx.profiles.list(user.id)]


@router.post("/profiles", status_code=201)
def create_profile(
    body: ProfileCreateRequest, user: AuthenticatedUser = Depends(current_user), ctx: AppContext = Depends(get_ctx)
) -> dict[str, Any]:
    try:
        stored = ctx.profiles.create(body.name, user.id)
    except ProfileConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise unprocessable(exc) from exc
    except ProfileStorageError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return profile_response(stored, ctx.profiles.active(user.id).id)


@router.post("/profiles/import", status_code=201)
def import_profile(
    body: ProfileImportRequest, user: AuthenticatedUser = Depends(current_user), ctx: AppContext = Depends(get_ctx)
) -> dict[str, Any]:
    try:
        stored = ctx.profiles.import_profile(body.data, user.id, body.name)
    except ProfileConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except (ValueError, ProfileNotFoundError) as exc:
        raise unprocessable(exc) from exc
    except ProfileStorageError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return profile_response(stored, ctx.profiles.active(user.id).id)


@router.get("/profiles/{profile_id}")
def get_profile(
    profile_id: str, user: AuthenticatedUser = Depends(current_user), ctx: AppContext = Depends(get_ctx)
) -> dict[str, Any]:
    stored = _get(ctx, profile_id, user)
    return profile_response(stored, ctx.profiles.active(user.id).id)


@router.patch("/profiles/{profile_id}")
def rename_profile(
    profile_id: str,
    body: ProfileCreateRequest,
    user: AuthenticatedUser = Depends(current_user),
    ctx: AppContext = Depends(get_ctx),
) -> dict[str, Any]:
    stored = _get(ctx, profile_id, user)
    stored.name = body.name.strip()
    _save(ctx, stored, user)
    return profile_response(stored, ctx.profiles.active(user.id).id)


@router.post("/profiles/{profile_id}/activate")
def activate_profile(
    profile_id: str, user: AuthenticatedUser = Depends(current_user), ctx: AppContext = Depends(get_ctx)
) -> dict[str, Any]:
    try:
        stored = ctx.profiles.activate(profile_id, user.id)
    except ProfileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ProfileStorageError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    ctx.sync_profile_if_safe(stored, user)
    return profile_response(stored, stored.id)


@router.post("/profiles/{profile_id}/duplicate", status_code=201)
def duplicate_profile(
    profile_id: str,
    body: ProfileDuplicateRequest | None = None,
    user: AuthenticatedUser = Depends(current_user),
    ctx: AppContext = Depends(get_ctx),
) -> dict[str, Any]:
    try:
        stored = ctx.profiles.duplicate(profile_id, user.id, body.name if body else None)
    except ProfileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ProfileConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise unprocessable(exc) from exc
    return profile_response(stored, ctx.profiles.active(user.id).id)


@router.delete("/profiles/{profile_id}")
def delete_profile(
    profile_id: str, user: AuthenticatedUser = Depends(current_user), ctx: AppContext = Depends(get_ctx)
) -> dict[str, str]:
    try:
        active_id = ctx.profiles.delete(profile_id, user.id)
        active = ctx.profiles.get(active_id, user.id)
    except ProfileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ProfileConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ProfileStorageError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    ctx.sync_profile_if_safe(active, user)
    return {"deleted": profile_id, "active_profile_id": active.id}


def _download(data: dict[str, Any], filename: str) -> Response:
    return Response(
        json.dumps(data, indent=2, allow_nan=False),
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="{filename}"', "Cache-Control": "no-store"},
    )


def _file_slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.casefold()).strip("-")[:40] or "profile"


@router.get("/profiles/{profile_id}/export")
def export_profile(
    profile_id: str, user: AuthenticatedUser = Depends(current_user), ctx: AppContext = Depends(get_ctx)
) -> Response:
    stored = _get(ctx, profile_id, user)
    return _download(ctx.profiles.export(profile_id, user.id), f"owlnyx-{_file_slug(stored.name)}.json")


@router.get("/profiles/{profile_id}/export/desktop")
def export_desktop_settings(
    profile_id: str, user: AuthenticatedUser = Depends(current_user), ctx: AppContext = Depends(get_ctx)
) -> Response:
    _get(ctx, profile_id, user)
    return _download(ctx.profiles.desktop_settings(profile_id, user.id), "settings.json")


@router.get("/profiles/{profile_id}/gestures")
def profile_gestures(
    profile_id: str, user: AuthenticatedUser = Depends(current_user), ctx: AppContext = Depends(get_ctx)
) -> list[dict[str, Any]]:
    return gesture_rows(_get(ctx, profile_id, user).profile)


@router.post("/profiles/{profile_id}/gestures/enroll", status_code=201)
def enroll_gesture(
    profile_id: str,
    body: EnrollmentRequest,
    user: AuthenticatedUser = Depends(current_user),
    ctx: AppContext = Depends(get_ctx),
) -> dict[str, Any]:
    if not body.name.strip():
        raise HTTPException(status_code=422, detail="Gesture name cannot be blank.")
    if len(body.samples) < MIN_SAMPLES:
        raise HTTPException(status_code=422, detail=f"At least {MIN_SAMPLES} landmark samples are required.")
    if len(body.samples) > MAX_ENROLLMENT_SAMPLES:
        raise HTTPException(
            status_code=422, detail=f"A single enrollment cannot exceed {MAX_ENROLLMENT_SAMPLES} landmark samples."
        )
    stored = _get(ctx, profile_id, user)
    profile = stored.profile
    if any(gesture.name.casefold() == body.name.strip().casefold() for gesture in profile.custom):
        raise HTTPException(status_code=409, detail=f'You already have a gesture called "{body.name.strip()}".')
    try:
        features, labels, outlines, ready_poses = _landmark_arrays(body.samples, ctx.config.recognizer)
        shown_poses = [pose for pose in ready_poses if pose]
        if len(shown_poses) > len(ready_poses) / 2:
            pose_id = max(set(shown_poses), key=shown_poses.count)
            custom = profile.gesture_using_pose(pose_id)
            if custom is not None:
                raise RecordingError(f'That pose is already used by "{custom.name}". Choose another pose.')
            if any(pose == pose_id and profile.bindings[key].enabled for key, pose in POSE_BUILTINS.items()):
                raise RecordingError(
                    f'That pose is the built-in "{READY_POSES[pose_id].name}" gesture. '
                    "Turn it off on the Gestures page first, or choose another pose."
                )
        existing = [
            (gesture.name, np.asarray(gesture.template), gesture.threshold)
            for gesture in profile.custom
            if gesture.enabled and gesture.template
        ]
        template, threshold = build_template(features, labels, profile.builtin_enabled, existing)
    except (RecordingError, ValueError) as exc:
        raise unprocessable(exc) from exc
    gesture = CustomGesture(
        id=new_custom_id(),
        name=body.name.strip(),
        template=template,
        threshold=threshold,
        outline=build_outline(outlines),
        sample_count=len(features),
    )
    profile.custom.append(gesture)
    _save(ctx, stored, user)
    row = next(item for item in gesture_rows(profile) if item["id"] == gesture.id)
    return {**row, "samples_used": len(features)}


@router.patch("/profiles/{profile_id}/gestures/{gesture_id}")
def update_gesture(
    profile_id: str,
    gesture_id: str,
    body: GestureUpdateRequest,
    user: AuthenticatedUser = Depends(current_user),
    ctx: AppContext = Depends(get_ctx),
) -> dict[str, Any]:
    if not body.model_fields_set:
        raise HTTPException(status_code=422, detail="Provide a gesture name or enabled state.")
    stored = _get(ctx, profile_id, user)
    if gesture_id in ENTRIES:
        if body.name is not None:
            raise HTTPException(status_code=422, detail="Built-in gestures can't be renamed.")
        if body.enabled is not None:
            set_builtin_enabled(stored.profile, gesture_id, body.enabled)
    else:
        gesture = stored.profile.find_custom(gesture_id)
        if gesture is None:
            raise HTTPException(status_code=404, detail=f"Gesture '{gesture_id}' was not found.")
        if body.name is not None:
            gesture.name = body.name.strip()
        if body.enabled is not None:
            gesture.enabled = body.enabled
    _save(ctx, stored, user)
    return next(item for item in gesture_rows(stored.profile) if item["id"] == gesture_id)


@router.delete("/profiles/{profile_id}/gestures/{gesture_id}")
def delete_gesture(
    profile_id: str,
    gesture_id: str,
    user: AuthenticatedUser = Depends(current_user),
    ctx: AppContext = Depends(get_ctx),
) -> dict[str, str]:
    stored = _get(ctx, profile_id, user)
    if gesture_id in ENTRIES:
        raise HTTPException(status_code=422, detail="Built-in gestures can be turned off, but not deleted.")
    gesture = stored.profile.find_custom(gesture_id)
    if gesture is None:
        raise HTTPException(status_code=404, detail=f"Gesture '{gesture_id}' was not found.")
    stored.profile.custom.remove(gesture)
    _save(ctx, stored, user)
    return {"deleted": gesture_id}


@router.get("/profiles/{profile_id}/mappings")
def list_mappings(
    profile_id: str, user: AuthenticatedUser = Depends(current_user), ctx: AppContext = Depends(get_ctx)
) -> list[dict[str, Any]]:
    try:
        return ctx.profiles.list_mappings(profile_id, user.id)
    except ProfileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.put("/profiles/{profile_id}/mappings/{gesture_id}")
def save_mapping(
    profile_id: str,
    gesture_id: str,
    body: ActionMappingRequest,
    user: AuthenticatedUser = Depends(current_user),
    ctx: AppContext = Depends(get_ctx),
) -> dict[str, Any]:
    if not body.action_type.strip():
        raise HTTPException(status_code=422, detail="Action type cannot be blank.")
    try:
        return ctx.profiles.set_mapping(
            profile_id, gesture_id, body.action_type, body.action_config, body.enabled, user.id
        )
    except ProfileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise unprocessable(exc) from exc


@router.delete("/profiles/{profile_id}/mappings/{gesture_id}", status_code=204)
def remove_mapping(
    profile_id: str,
    gesture_id: str,
    user: AuthenticatedUser = Depends(current_user),
    ctx: AppContext = Depends(get_ctx),
) -> Response:
    try:
        ctx.profiles.delete_mapping(profile_id, gesture_id, user.id)
    except ProfileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return Response(status_code=204)


@router.get("/profiles/{profile_id}/settings")
def profile_settings(
    profile_id: str, user: AuthenticatedUser = Depends(current_user), ctx: AppContext = Depends(get_ctx)
) -> dict[str, Any]:
    return _settings(_get(ctx, profile_id, user))


@router.patch("/profiles/{profile_id}/settings")
def update_profile_settings(
    profile_id: str,
    body: ProfileSettingsRequest,
    user: AuthenticatedUser = Depends(current_user),
    ctx: AppContext = Depends(get_ctx),
) -> dict[str, Any]:
    if not body.model_fields_set:
        raise HTTPException(status_code=422, detail="Provide at least one setting.")
    stored = _get(ctx, profile_id, user)
    general = stored.profile.general
    if body.swipe_distance is not None:
        general.swipe_distance = body.swipe_distance
    if body.show_preview is not None:
        general.show_preview = body.show_preview
    if body.practice_mode is not None:
        general.practice_mode = body.practice_mode
    _save(ctx, stored, user)
    return _settings(stored)
