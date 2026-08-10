from __future__ import annotations

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from apps.api.app.auth.database import SessionLocal
from apps.api.app.auth.models import User
from apps.api.app.auth.utils import verify_token
from apps.api.app.notifications.manager import NotificationManager, get_manager

router = APIRouter(prefix="/ws", tags=["الإشعارات"])


@router.websocket("/notifications")
async def websocket_notifications(
    ws: WebSocket,
    token: str = "",
):
    """WebSocket endpoint for real-time notifications.

    Connect with:
        ws://host:8000/ws/notifications?token=<jwt_token>

    The server sends JSON messages like:
        {"event": "user_registered", "data": {...}, "timestamp": "..."}
    """
    await ws.accept()

    if not token:
        await ws.close(code=4001, reason="Token is required")
        return

    payload = verify_token(token)
    if payload is None:
        await ws.close(code=4001, reason="Invalid or expired token")
        return

    user_id: str | None = payload.get("sub")
    if user_id is None:
        await ws.close(code=4001, reason="Invalid token payload")
        return

    db = SessionLocal()
    try:
        user = db.query(User).filter(User.id == user_id, User.is_active == True).first()
        if user is None:
            await ws.close(code=4001, reason="User not found or inactive")
            return
        u_id = user.id
        u_role = user.role
    finally:
        db.close()

    manager: NotificationManager = get_manager()
    await manager.connect(ws, user_id=u_id, role=u_role)

    try:
        # Send initial connection confirmation
        await ws.send_json({
            "event": "connected",
            "data": {"user_id": u_id, "role": u_role},
        })

        # Keep connection alive — handle incoming (user pings)
        while True:
            data = await ws.receive_text()
            if data == "ping":
                await ws.send_json({"event": "pong"})
    except WebSocketDisconnect:
        pass
    finally:
        manager.disconnect(ws, user_id=u_id, role=u_role)

