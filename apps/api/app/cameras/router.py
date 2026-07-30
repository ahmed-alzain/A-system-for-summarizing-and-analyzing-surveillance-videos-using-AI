from __future__ import annotations

import threading
import cv2
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session as DBSession

from apps.api.app.auth.database import get_db
from apps.api.app.auth.models import Camera, CameraPermission, User
from apps.api.app.auth.schemas import UserCameraGroup
from apps.api.app.auth.schemas import (
    CameraCreate,
    CameraPermissionCreate,
    CameraPermissionResponse,
    CameraResponse,
    CameraUpdate,
    MessageResponse,
)
from apps.api.app.auth.utils import (
    get_current_user,
    log_audit,
    require_permission,
    require_role,
)

router = APIRouter(prefix="/cameras", tags=["الكاميرات"])


# ── List Cameras ──────────────────────────────────────────────────────────────


@router.get("/", response_model=list[CameraResponse])
def list_cameras(
    db: DBSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """عرض الكاميرات المتاحة للمستخدم.

    المشرف ير كل الكاميرات. المستخدم العادي يرى الكاميرات المصرح له بها فقط.
    """
    if current_user.role == "admin":
        cameras = db.query(Camera).order_by(Camera.created_at.desc()).all()
    else:
        # Get cameras where user has permission
        cameras = (
            db.query(Camera)
            .join(CameraPermission, CameraPermission.camera_id == Camera.id)
            .filter(CameraPermission.user_id == current_user.id)
            .order_by(Camera.created_at.desc())
            .all()
        )
    return cameras


# ── Admin: Cameras Grouped by User ──────────────────────────────────────────


@router.get("/by-user", response_model=list[UserCameraGroup])
def list_cameras_by_user(
    db: DBSession = Depends(get_db),
    _: User = Depends(require_role("admin")),
):
    """[مشرف] عرض الكاميرات مجمّعة حسب المستخدم."""
    users = db.query(User).filter(User.role == "user").order_by(User.created_at.desc()).all()
    result = []
    for user in users:
        cameras = (
            db.query(Camera)
            .filter(Camera.created_by == user.id)
            .order_by(Camera.is_default.desc(), Camera.created_at.asc())
            .all()
        )
        default_count = sum(1 for c in cameras if c.is_default)
        additional_count = sum(1 for c in cameras if not c.is_default)
        result.append(UserCameraGroup(
            user_id=user.id,
            username=user.username,
            full_name=user.full_name,
            email=user.email,
            is_active=user.is_active,
            max_cameras=user.max_cameras,
            cameras=[CameraResponse.model_validate(c) for c in cameras],
            default_camera_count=default_count,
            additional_camera_count=additional_count,
        ))
    return result


# ── Get Single Camera ─────────────────────────────────────────────────────────


@router.get("/{camera_id}", response_model=CameraResponse)
def get_camera(
    camera_id: str,
    db: DBSession = Depends(get_db),
    _: User = Depends(require_permission()),
):
    """عرض معلومات كاميرا محددة."""
    camera = db.query(Camera).filter(Camera.id == camera_id).first()
    if camera is None:
        raise HTTPException(status_code=404, detail="الكاميرا غير موجودة")
    return camera


# ── Create Camera ─────────────────────────────────────────────────────────────


@router.post("/", response_model=CameraResponse, status_code=201)
def create_camera(
    request: CameraCreate,
    db: DBSession = Depends(get_db),
    current_user: User = Depends(require_role("admin", "user")),
):
    """إضافة كاميرا جديدة.

    كل مستخدم يحصل على كاميرا افتراضية عند التسجيل.
    max_cameras يمثل العدد الإضافي فوق الكاميرا الافتراضية.
    """
    # Check camera limit for non-admin users
    if current_user.role != "admin":
        # Count additional cameras (excluding the default one)
        additional_camera_count = (
            db.query(Camera)
            .filter(Camera.created_by == current_user.id, Camera.is_default == False)
            .count()
        )
        if current_user.max_cameras > 0 and additional_camera_count >= current_user.max_cameras:
            raise HTTPException(
                status_code=403,
                detail=f"لقد وصلت الحد الأقصى للكاميرات الإضافية ({current_user.max_cameras}). يرجى التواصل مع المسؤول لزيادة الحد."
            )

    camera = Camera(
        name=request.name,
        location=request.location,
        rtsp_url=request.rtsp_url,
        ip_address=request.ip_address,
        port=request.port,
        camera_type=request.camera_type,
        config=request.config,
        is_default=False,
        created_by=current_user.id,
    )
    db.add(camera)
    db.flush()  # Get camera.id

    # Auto-grant admin permission to the creator
    perm = CameraPermission(
        user_id=current_user.id,
        camera_id=camera.id,
        permission="admin",
    )
    db.add(perm)
    db.commit()
    db.refresh(camera)

    log_audit(db, "camera.create", user_id=current_user.id, resource_id=camera.id)
    return camera


# ── Update Camera ─────────────────────────────────────────────────────────────


@router.patch("/{camera_id}", response_model=CameraResponse)
def update_camera(
    camera_id: str,
    request: CameraUpdate,
    db: DBSession = Depends(get_db),
    current_user: User = Depends(require_permission()),
):
    """تحديث بيانات كاميرا."""
    camera = db.query(Camera).filter(Camera.id == camera_id).first()
    if camera is None:
        raise HTTPException(status_code=404, detail="الكاميرا غير موجودة")

    if request.name is not None:
        camera.name = request.name
    if request.location is not None:
        camera.location = request.location
    if request.rtsp_url is not None:
        camera.rtsp_url = request.rtsp_url
    if request.ip_address is not None:
        camera.ip_address = request.ip_address
    if request.port is not None:
        camera.port = request.port
    if request.camera_type is not None:
        camera.camera_type = request.camera_type
    if request.status is not None:
        camera.status = request.status
    if request.is_active is not None:
        camera.is_active = request.is_active
    if request.config is not None:
        camera.config = request.config

    db.commit()
    db.refresh(camera)
    log_audit(db, "camera.update", user_id=current_user.id, resource_id=camera_id)
    return camera


# ── Delete Camera ─────────────────────────────────────────────────────────────


@router.delete("/{camera_id}", response_model=MessageResponse)
def delete_camera(
    camera_id: str,
    db: DBSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """حذف كاميرا. المشرف يحذف أي كاميرا، المستخدم يحذف كاميرته فقط."""
    camera = db.query(Camera).filter(Camera.id == camera_id).first()
    if camera is None:
        raise HTTPException(status_code=404, detail="الكاميرا غير موجودة")

    # Admin can delete any camera, users can only delete cameras they created
    if current_user.role != "admin" and camera.created_by != current_user.id:
        raise HTTPException(status_code=403, detail="ليس لديك صلاحية حذف هذه الكاميرا")

    db.delete(camera)
    db.commit()
    log_audit(db, "camera.delete", user_id=current_user.id, resource_id=camera_id)
    return MessageResponse(message="تم حذف الكاميرا بنجاح")


# ── Camera Permissions ────────────────────────────────────────────────────────


@router.get("/{camera_id}/permissions", response_model=list[CameraPermissionResponse])
def list_camera_permissions(
    camera_id: str,
    db: DBSession = Depends(get_db),
    _: User = Depends(require_permission()),
):
    """عرض صلاحيات كاميرا محددة."""
    perms = (
        db.query(CameraPermission)
        .filter(CameraPermission.camera_id == camera_id)
        .all()
    )
    return perms


@router.post("/permissions", response_model=CameraPermissionResponse, status_code=201)
def grant_camera_permission(
    request: CameraPermissionCreate,
    db: DBSession = Depends(get_db),
    current_user: User = Depends(require_role("admin")),
):
    """[مشرف] منح صلاحية لمستخدم على كاميرا."""
    # Check if permission already exists
    existing = (
        db.query(CameraPermission)
        .filter(
            CameraPermission.user_id == request.user_id,
            CameraPermission.camera_id == request.camera_id,
        )
        .first()
    )
    if existing:
        raise HTTPException(status_code=400, detail="الصلاحية موجودة مسبقاً")

    perm = CameraPermission(
        user_id=request.user_id,
        camera_id=request.camera_id,
        permission=request.permission,
    )
    db.add(perm)
    db.commit()
    db.refresh(perm)
    log_audit(
        db, "camera.grant_permission",
        user_id=current_user.id,
        resource_id=request.camera_id,
    )
    return perm


@router.delete("/permissions/{permission_id}", response_model=MessageResponse)
def revoke_camera_permission(
    permission_id: str,
    db: DBSession = Depends(get_db),
    current_user: User = Depends(require_role("admin")),
):
    """[مشرف] إلغاء صلاحية مستخدم على كاميرا."""
    perm = db.query(CameraPermission).filter(CameraPermission.id == permission_id).first()
    if perm is None:
        raise HTTPException(status_code=404, detail="الصلاحية غير موجودة")
    db.delete(perm)
    db.commit()
    log_audit(db, "camera.revoke_permission", user_id=current_user.id, resource_id=permission_id)
    return MessageResponse(message="تم إلغاء الصلاحية بنجاح")


# ── Test Camera Connection ────────────────────────────────────────────────────


@router.post("/{camera_id}/test", response_model=CameraResponse)
def test_camera_connection(
    camera_id: str,
    db: DBSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """اختبار اتصال الكاميرا وتحديث حالتها."""
    camera = db.query(Camera).filter(Camera.id == camera_id).first()
    if camera is None:
        raise HTTPException(status_code=404, detail="الكاميرا غير موجودة")

    # Admin or camera creator can test
    if current_user.role != "admin" and camera.created_by != current_user.id:
        raise HTTPException(status_code=403, detail="ليس لديك صلاحية اختبار هذه الكاميرا")

    source = camera.rtsp_url or camera.ip_address or "0"
    if not source or source == "0":
        # USB webcam or no source — try default webcam
        source = 0

    # ── Timeout-protected connection test ──
    # cv2.VideoCapture can hang indefinitely on unreachable RTSP/IP URLs,
    # so we run it in a separate thread with a hard timeout.
    _result: dict = {"status": "error"}
    _timeout_sec = 8  # seconds — generous enough for local RTSP, short enough to not block the UI

    def _try_connect() -> None:
        cap = None
        try:
            cap = cv2.VideoCapture(source)
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

            if cap.isOpened():
                # Try to read one frame — this is where hangs happen for dead streams
                ret, frame = cap.read()
                if ret and frame is not None:
                    _result["status"] = "online"
                else:
                    _result["status"] = "error"
            else:
                _result["status"] = "offline"
        except Exception:
            _result["status"] = "error"
        finally:
            if cap is not None:
                try:
                    cap.release()
                except Exception:
                    pass

    thread = threading.Thread(target=_try_connect, daemon=True)
    thread.start()
    thread.join(timeout=_timeout_sec)

    if thread.is_alive():
        # Thread is still running — connection timed out
        _result["status"] = "offline"
        # Note: the thread will eventually die on its own (daemon=True),
        # and the cap.release() in its finally block will free resources.

    camera.status = _result["status"]

    db.commit()
    db.refresh(camera)
    log_audit(db, "camera.test_connection", user_id=current_user.id, resource_id=camera_id)
    return camera
