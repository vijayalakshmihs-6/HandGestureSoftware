"""Public request and response models for the recognition-only API."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

from backend.auth import validate_desktop_password


class LandmarkPayload(BaseModel):
    image: list[list[float]]
    world: list[list[float]]
    aspect: float


class RecognitionEvent(BaseModel):
    type: Literal["recognition"] = "recognition"
    sequence: int
    gesture_label: str | None = None
    detected: bool
    timestamp: str
    # The label being held towards confirmation, and how far along it is from 0 to 1.
    candidate_label: str | None = None
    hold_progress: float = 0.0
    landmarks: LandmarkPayload | None = None
    handedness: str | None = None
    confidence: float | None = None


class ProfileCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=64)


class ProfileDuplicateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=64)


class ProfileImportRequest(BaseModel):
    data: dict[str, Any]
    name: str | None = Field(default=None, min_length=1, max_length=64)


class EnrollmentRequest(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    samples: list[LandmarkPayload]


class GestureResponse(BaseModel):
    id: str
    name: str
    kind: str
    enabled: bool


class ProfileResponse(BaseModel):
    id: str
    name: str
    active: bool
    gestures: list[GestureResponse]


class RegisterRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    name: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=12, max_length=128)


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=128)


class DesktopRegisterRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    name: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=8, max_length=128)

    @field_validator("password")
    @classmethod
    def validate_password(cls, password: str) -> str:
        return validate_desktop_password(password)


class AuthUserResponse(BaseModel):
    id: str
    email: str
    name: str
    created_at: str


class AccountUpdateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=64)


class PasswordChangeRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=12, max_length=128)


class AccountDeleteRequest(BaseModel):
    password: str = Field(min_length=1, max_length=128)


class RecognitionStartRequest(BaseModel):
    source: Literal["camera", "demo"] = "camera"


class ActionMappingRequest(BaseModel):
    action_type: str = Field(min_length=1, max_length=64)
    action_config: dict[str, object] = Field(default_factory=dict)
    enabled: bool = False


class GestureUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=64)
    enabled: bool | None = None


class ProfileSettingsRequest(BaseModel):
    swipe_distance: float | None = Field(default=None, gt=0, le=1, allow_inf_nan=False)
    show_preview: bool | None = None
    practice_mode: bool | None = None
