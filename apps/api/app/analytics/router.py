from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session as DBSession

from apps.api.app.auth.database import get_db
from apps.api.app.auth.models import AuditLog, Camera, CameraPermission, User
from apps.api.app.auth.utils import get_current_user, require_role

router = APIRouter(prefix="/analytics", tags=["التحليلات"])


@router.get("/stats")
def get_dashboard_stats(
    db: DBSession = Depends(get_db),
    _=Depends(require_role("admin")),
):
    """[مشرف] إحصائيات عامة للوحة التحكم."""
    now = datetime.now(timezone.utc)
    month_ago = now - timedelta(days=30)

    total_users = db.query(User).count()
    active_users = db.query(User).filter(User.is_active == True).count()
    new_users_month = db.query(User).filter(User.created_at >= month_ago).count()

    total_cameras = db.query(Camera).count()
    online_cameras = db.query(Camera).filter(Camera.status == "online").count()
    offline_cameras = db.query(Camera).filter(Camera.status == "offline").count()

    total_permissions = db.query(CameraPermission).count()

    total_audit_events = db.query(AuditLog).count()
    recent_events = db.query(AuditLog).filter(AuditLog.created_at >= month_ago).count()

    # Unique action types for breakdown
    action_counts = (
        db.query(AuditLog.action, func.count(AuditLog.id).label("count"))
        .group_by(AuditLog.action)
        .order_by(func.count(AuditLog.id).desc())
        .limit(10)
        .all()
    )

    # Users by role
    role_counts = (
        db.query(User.role, func.count(User.id).label("count"))
        .group_by(User.role)
        .all()
    )

    return {
        "users": {
            "total": total_users,
            "active": active_users,
            "new_this_month": new_users_month,
            "by_role": {role: count for role, count in role_counts},
        },
        "cameras": {
            "total": total_cameras,
            "online": online_cameras,
            "offline": offline_cameras,
            "permissions_granted": total_permissions,
        },
        "activity": {
            "total_events": total_audit_events,
            "recent_month": recent_events,
            "top_actions": [
                {"action": action, "count": count}
                for action, count in action_counts
            ],
        },
    }


@router.get("/activity-timeline")
def get_activity_timeline(
    days: int = 14,
    db: DBSession = Depends(get_db),
    _=Depends(require_role("admin")),
):
    """[مشرف] نشاط يومي للأيام الأخيرة — للرسوم البيانية."""
    now = datetime.now(timezone.utc)
    start = now - timedelta(days=days)

    daily_counts = (
        db.query(
            func.date(AuditLog.created_at).label("day"),
            func.count(AuditLog.id).label("count"),
        )
        .filter(AuditLog.created_at >= start)
        .group_by(func.date(AuditLog.created_at))
        .order_by(func.date(AuditLog.created_at))
        .all()
    )

    # Fill in missing days with 0
    counts_map: dict[str, int] = {row.day: row.count for row in daily_counts}
    timeline: list[dict] = []
    for i in range(days):
        day = (start + timedelta(days=i)).strftime("%Y-%m-%d")
        timeline.append({
            "date": day,
            "count": counts_map.get(day, 0),
        })

    return timeline


@router.get("/user-growth")
def get_user_growth(
    days: int = 30,
    db: DBSession = Depends(get_db),
    _=Depends(require_role("admin")),
):
    """[مشرف] نمو المستخدمين خلال فترة — للرسوم البيانية."""
    now = datetime.now(timezone.utc)
    start = now - timedelta(days=days)

    daily_signups = (
        db.query(
            func.date(User.created_at).label("day"),
            func.count(User.id).label("count"),
        )
        .filter(User.created_at >= start)
        .group_by(func.date(User.created_at))
        .order_by(func.date(User.created_at))
        .all()
    )

    counts_map: dict[str, int] = {row.day: row.count for row in daily_signups}
    timeline: list[dict] = []
    cumulative = 0
    for i in range(days):
        day = (start + timedelta(days=i)).strftime("%Y-%m-%d")
        cumulative += counts_map.get(day, 0)
        timeline.append({
            "date": day,
            "signups": counts_map.get(day, 0),
            "total": cumulative,
        })

    return timeline
