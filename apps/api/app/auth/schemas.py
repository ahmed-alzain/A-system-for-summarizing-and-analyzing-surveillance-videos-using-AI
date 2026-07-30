from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, EmailStr, Field


# ── Auth ──────────────────────────────────────────────────────────────────────


class LoginRequest(BaseModel):
    username: str
    password: str


class RegisterRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=100)
    email: EmailStr
    password: str = Field(..., min_length=6)
    full_name: str | None = None
    phone: str | None = None


class RefreshRequest(BaseModel):
    refresh_token: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int = 3600  # seconds


# ── User ──────────────────────────────────────────────────────────────────────


class UserResponse(BaseModel):
    id: str
    username: str
    email: str
    full_name: str | None = None
    role: str
    max_cameras: int = 0
    phone: str | None = None
    avatar_url: str | None = None
    is_active: bool
    last_login: datetime | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class UserUpdate(BaseModel):
    full_name: str | None = None
    email: EmailStr | None = None
    phone: str | None = None
    role: str | None = None
    max_cameras: int | None = None
    is_active: bool | None = None


class UserPasswordChange(BaseModel):
    old_password: str
    new_password: str = Field(..., min_length=6)


# ── Camera ────────────────────────────────────────────────────────────────────


class CameraCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    location: str | None = None
    rtsp_url: str | None = None
    ip_address: str | None = None
    port: int | None = None
    camera_type: str = Field(default="rtsp", pattern=r"^(rtsp|usb|file|ip)$")
    config: dict[str, Any] | None = None


class CameraUpdate(BaseModel):
    name: str | None = None
    location: str | None = None
    rtsp_url: str | None = None
    ip_address: str | None = None
    port: int | None = None
    camera_type: str | None = None
    status: str | None = None
    is_active: bool | None = None
    config: dict[str, Any] | None = None


class CameraResponse(BaseModel):
    id: str
    name: str
    location: str | None = None
    rtsp_url: str | None = None
    ip_address: str | None = None
    port: int | None = None
    camera_type: str
    status: str
    is_active: bool
    is_default: bool = False
    config: dict[str, Any] | None = None
    created_by: str | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# ── Camera Permission ─────────────────────────────────────────────────────────


class CameraPermissionCreate(BaseModel):
    user_id: str
    camera_id: str
    permission: str = Field(default="view", pattern=r"^(view|manage|admin)$")


class CameraPermissionResponse(BaseModel):
    id: str
    user_id: str
    camera_id: str
    permission: str
    created_at: datetime

    model_config = {"from_attributes": True}


# ── Generic ───────────────────────────────────────────────────────────────────


class UserCameraGroup(BaseModel):
    user_id: str
    username: str
    full_name: str | None = None
    email: str
    is_active: bool
    max_cameras: int = 0
    cameras: list[CameraResponse] = []
    default_camera_count: int = 0
    additional_camera_count: int = 0

    model_config = {"from_attributes": True}


class MessageResponse(BaseModel):
    message: str
    detail: str | None = None
