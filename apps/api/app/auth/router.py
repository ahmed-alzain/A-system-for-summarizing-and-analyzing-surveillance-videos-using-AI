from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session as DBSession

from apps.api.app.auth.database import get_db
from apps.api.app.auth.models import Camera, CameraPermission, Session, User
from apps.api.app.auth.schemas import (
    LoginRequest,
    MessageResponse,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
    UserPasswordChange,
    UserResponse,
    UserUpdate,
)
from apps.api.app.auth.utils import (
    create_access_token,
    create_refresh_token,
    get_current_user,
    hash_password,
    log_audit,
    require_role,
    verify_password,
    verify_token,
    ACCESS_TOKEN_EXPIRE_MINUTES,
)

router = APIRouter(prefix="/auth", tags=["المصادقة"])


# ── Register ──────────────────────────────────────────────────────────────────


@router.post("/register", response_model=TokenResponse, status_code=201)
def register(request: RegisterRequest, db: DBSession = Depends(get_db)):
    """إنشاء حساب مستخدم جديد."""
    # Check duplicates
    if db.query(User).filter(User.username == request.username).first():
        raise HTTPException(status_code=400, detail="اسم المستخدم موجود مسبقاً")
    if db.query(User).filter(User.email == request.email).first():
        raise HTTPException(status_code=400, detail="البريد الإلكتروني موجود مسبقاً")

    user = User(
        username=request.username,
        email=request.email,
        password_hash=hash_password(request.password),
        full_name=request.full_name or request.username,
        phone=request.phone,
        role="user",
    )
    db.add(user)
    db.flush()  # Get user.id before commit

    # Create a default camera for the new user
    default_camera = Camera(
        name=f"كاميرا {request.full_name or request.username}",
        location="الموقع الافتراضي",
        camera_type="rtsp",
        status="offline",
        is_active=True,
        is_default=True,
        created_by=user.id,
    )
    db.add(default_camera)
    db.flush()  # Get camera.id

    # Grant admin permission on the default camera to the user
    default_perm = CameraPermission(
        user_id=user.id,
        camera_id=default_camera.id,
        permission="admin",
    )
    db.add(default_perm)

    access_token = create_access_token({"sub": user.id, "role": user.role})
    refresh_token = create_refresh_token({"sub": user.id})

    # Store session
    session = Session(
        user_id=user.id,
        token=access_token,
        refresh_token=refresh_token,
        expires_at=datetime.now(timezone.utc),
    )
    db.add(session)
    db.commit()

    log_audit(db, "user.register", user_id=user.id, details={"username": request.username, "default_camera_id": default_camera.id})

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )


# ── Login ─────────────────────────────────────────────────────────────────────


@router.post("/login", response_model=TokenResponse)
def login(request: LoginRequest, db: DBSession = Depends(get_db)):
    """تسجيل الدخول باستخدام اسم المستخدم وكلمة المرور."""
    user = db.query(User).filter(User.username == request.username).first()
    if user is None:
        raise HTTPException(status_code=401, detail="اسم المستخدم أو كلمة المرور غير صحيحة")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="الحساب معطل. يرجى التواصل مع المسؤول")

    if not verify_password(request.password, user.password_hash):
        raise HTTPException(status_code=401, detail="اسم المستخدم أو كلمة المرور غير صحيحة")

    # Update last login
    user.last_login = datetime.now(timezone.utc)

    access_token = create_access_token({"sub": user.id, "role": user.role})
    refresh_token = create_refresh_token({"sub": user.id})

    # Store session
    session = Session(
        user_id=user.id,
        token=access_token,
        refresh_token=refresh_token,
        expires_at=datetime.now(timezone.utc),
    )
    db.add(session)
    db.commit()

    log_audit(db, "user.login", user_id=user.id, details={"username": user.username})

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )


# ── Refresh Token ─────────────────────────────────────────────────────────────


@router.post("/refresh", response_model=TokenResponse)
def refresh(request: RefreshRequest, db: DBSession = Depends(get_db)):
    """تحديث رمز الدخول باستخدام رمز التحديث."""
    payload = verify_token(request.refresh_token)
    if payload is None or payload.get("type") != "refresh":
        raise HTTPException(status_code=401, detail="رمز التحديث غير صالح")

    user_id = payload.get("sub")
    user = db.query(User).filter(User.id == user_id, User.is_active == True).first()
    if user is None:
        raise HTTPException(status_code=401, detail="المستخدم غير موجود")

    access_token = create_access_token({"sub": user.id, "role": user.role})
    new_refresh_token = create_refresh_token({"sub": user.id})

    return TokenResponse(
        access_token=access_token,
        refresh_token=new_refresh_token,
        expires_in=ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )


# ── Me (current user profile) ─────────────────────────────────────────────────


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)):
    """عرض الملف الشخصي للمستخدم الحالي."""
    return current_user


@router.patch("/me", response_model=UserResponse)
def update_me(
    update: UserUpdate,
    current_user: User = Depends(get_current_user),
    db: DBSession = Depends(get_db),
):
    """تحديث الملف الشخصي للمستخدم الحالي."""
    if update.email is not None:
        existing = db.query(User).filter(User.email == update.email, User.id != current_user.id).first()
        if existing:
            raise HTTPException(status_code=400, detail="البريد الإلكتروني مستخدم مسبقاً")
        current_user.email = update.email
    if update.full_name is not None:
        current_user.full_name = update.full_name
    if update.phone is not None:
        current_user.phone = update.phone
    db.commit()
    db.refresh(current_user)
    return current_user


@router.post("/me/change-password", response_model=MessageResponse)
def change_password(
    request: UserPasswordChange,
    current_user: User = Depends(get_current_user),
    db: DBSession = Depends(get_db),
):
    """تغيير كلمة المرور."""
    if not verify_password(request.old_password, current_user.password_hash):
        raise HTTPException(status_code=400, detail="كلمة المرور القديمة غير صحيحة")
    current_user.password_hash = hash_password(request.new_password)
    db.commit()
    log_audit(db, "user.change_password", user_id=current_user.id)
    return MessageResponse(message="تم تغيير كلمة المرور بنجاح")


# ── Logout ────────────────────────────────────────────────────────────────────


@router.post("/logout", response_model=MessageResponse)
def logout(
    current_user: User = Depends(get_current_user),
    db: DBSession = Depends(get_db),
):
    """تسجيل الخروج وإنهاء جميع الجلسات."""
    db.query(Session).filter(Session.user_id == current_user.id).update({"is_revoked": True})
    db.commit()
    log_audit(db, "user.logout", user_id=current_user.id)
    return MessageResponse(message="تم تسجيل الخروج بنجاح")


# ── Admin: User Management ────────────────────────────────────────────────────


@router.get("/users", response_model=list[UserResponse])
def list_users(
    db: DBSession = Depends(get_db),
    _: User = Depends(require_role("admin")),
):
    """[مشرف] عرض جميع المستخدمين."""
    return db.query(User).order_by(User.created_at.desc()).all()


@router.get("/users/{user_id}", response_model=UserResponse)
def get_user(
    user_id: str,
    db: DBSession = Depends(get_db),
    _: User = Depends(require_role("admin")),
):
    """[مشرف] عرض معلومات مستخدم."""
    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise HTTPException(status_code=404, detail="المستخدم غير موجود")
    return user


@router.patch("/users/{user_id}", response_model=UserResponse)
def update_user(
    user_id: str,
    update: UserUpdate,
    db: DBSession = Depends(get_db),
    current_user: User = Depends(require_role("admin")),
):
    """[مشرف] تحديث بيانات مستخدم."""
    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise HTTPException(status_code=404, detail="المستخدم غير موجود")

    if update.role is not None:
        user.role = update.role
    if update.is_active is not None:
        user.is_active = update.is_active
    if update.max_cameras is not None:
        user.max_cameras = update.max_cameras
    if update.full_name is not None:
        user.full_name = update.full_name
    if update.email is not None:
        user.email = update.email
    if update.phone is not None:
        user.phone = update.phone

    db.commit()
    db.refresh(user)
    log_audit(db, "admin.update_user", user_id=current_user.id, resource_id=user_id)
    return user


@router.delete("/users/{user_id}", response_model=MessageResponse)
def delete_user(
    user_id: str,
    db: DBSession = Depends(get_db),
    current_user: User = Depends(require_role("admin")),
):
    """[مشرف] حذف مستخدم."""
    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise HTTPException(status_code=404, detail="المستخدم غير موجود")
    if user.id == current_user.id:
        raise HTTPException(status_code=400, detail="لا يمكن حذف حسابك الخاص")
    db.delete(user)
    db.commit()
    log_audit(db, "admin.delete_user", user_id=current_user.id, resource_id=user_id)
    return MessageResponse(message="تم حذف المستخدم بنجاح")
