from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone

import bcrypt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from sqlalchemy.orm import Session as DBSession

from apps.api.app.auth.database import get_db
from apps.api.app.auth.models import AuditLog, Session, User

# ── Constants ─────────────────────────────────────────────────────────────────

SECRET_KEY: str = os.environ.get(
    "SURVEILLANCE_JWT_SECRET",
    "change-me-in-production-use-a-real-secret-key-2024",
)
ALGORITHM: str = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES: int = int(
    os.environ.get("SURVEILLANCE_JWT_EXPIRE_MINUTES", "60")
)
REFRESH_TOKEN_EXPIRE_DAYS: int = int(
    os.environ.get("SURVEILLANCE_REFRESH_EXPIRE_DAYS", "7")
)

# ── Password Hashing ──────────────────────────────────────────────────────────

_scheme = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return bcrypt.checkpw(
        plain_password.encode("utf-8"),
        hashed_password.encode("utf-8"),
    )


# ── JWT Token ─────────────────────────────────────────────────────────────────


def create_access_token(data: dict) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire, "type": "access"})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


def create_refresh_token(data: dict) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS)
    to_encode.update({"exp": expire, "type": "refresh"})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


def verify_token(token: str) -> dict | None:
    """Verify a JWT token and return its payload, or None if invalid."""
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except JWTError:
        return None


# ── Current User Dependency ───────────────────────────────────────────────────


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_scheme),
    db: DBSession = Depends(get_db),
) -> User:
    """Extract the current authenticated user from the Bearer token.

    Raises 401 if the token is missing, invalid, or the user is inactive.
    """
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="مطلوب تسجيل الدخول. يرجى إضافة Bearer token في رأس Authorization",
            headers={"WWW-Authenticate": "Bearer"},
        )

    payload = verify_token(credentials.credentials)
    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="رمز الدخول غير صالح أو منتهي الصلاحية",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_id: str | None = payload.get("sub")
    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="رمز الدخول لا يحتوي على معرف مستخدم",
        )

    user = db.query(User).filter(User.id == user_id).first()
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="المستخدم غير موجود أو تم تعطيل الحساب",
        )

    return user


def get_optional_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_scheme),
    db: DBSession = Depends(get_db),
) -> User | None:
    """Same as get_current_user but returns None instead of 401 if no token."""
    if credentials is None:
        return None
    payload = verify_token(credentials.credentials)
    if payload is None:
        return None
    user_id = payload.get("sub")
    if user_id is None:
        return None
    user = db.query(User).filter(User.id == user_id, User.is_active == True).first()
    return user


# ── Role-Based Access Control ─────────────────────────────────────────────────


def require_role(*roles: str):
    """Dependency factory: require the user to have one of the specified roles.

    Usage:
        @router.get("/admin", dependencies=[Depends(require_role("admin"))])
    """

    def _check_role(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"ليس لديك صلاحية. الأدوار المطلوبة: {', '.join(roles)}",
            )
        return current_user

    return _check_role


def require_permission(camera_id_field: str = "camera_id"):
    """Dependency factory: require the user to have access to a specific camera.

    The camera_id is extracted from the request path or query parameter.
    Admins have access to all cameras.

    Usage:
        @router.get("/cameras/{camera_id}")
        def get_camera(camera_id: str, user: User = Depends(require_permission())): ...
    """

    def _check_permission(
        request: Request,
        current_user: User = Depends(get_current_user),
        db: DBSession = Depends(get_db),
    ) -> User:
        # Admins have full access
        if current_user.role == "admin":
            return current_user

        # Extract camera_id from path or query
        camera_id = request.path_params.get(camera_id_field) or request.query_params.get(camera_id_field)
        if camera_id is None:
            raise HTTPException(status_code=400, detail="معرف الكاميرا مطلوب")

        from apps.api.app.auth.models import CameraPermission

        perm = (
            db.query(CameraPermission)
            .filter(
                CameraPermission.user_id == current_user.id,
                CameraPermission.camera_id == camera_id,
            )
            .first()
        )
        if perm is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="ليس لديك صلاحية للوصول إلى هذه الكاميرا",
            )
        return current_user

    return _check_permission


# ── Audit Logging ─────────────────────────────────────────────────────────────


def log_audit(
    db: DBSession,
    action: str,
    user_id: str | None = None,
    resource_type: str | None = None,
    resource_id: str | None = None,
    details: dict | None = None,
    ip_address: str | None = None,
) -> AuditLog:
    entry = AuditLog(
        user_id=user_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        details=details,
        ip_address=ip_address,
    )
    db.add(entry)
    db.commit()
    return entry
