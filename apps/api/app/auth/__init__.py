from __future__ import annotations

from apps.api.app.auth.models import User, Camera, CameraPermission, Session, AuditLog
from apps.api.app.auth.schemas import (
    UserResponse, TokenResponse, LoginRequest, RegisterRequest,
    CameraCreate, CameraResponse, CameraPermissionCreate,
)
from apps.api.app.auth.database import get_db, init_db
from apps.api.app.auth.utils import (
    create_access_token, create_refresh_token, verify_token,
    hash_password, verify_password, get_current_user,
    require_role, require_permission,
)
