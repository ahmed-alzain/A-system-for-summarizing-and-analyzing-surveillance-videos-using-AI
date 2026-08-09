from __future__ import annotations

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session as DBSession

from apps.api.app.auth.database import get_db
from apps.api.app.auth.models import User
from apps.api.app.auth.utils import verify_token
from apps.api.app.notifications.manager import NotificationManager, get_manager

router = APIRouter(prefix="/ws", tags=["الإشعارات"])


@router.websocket("/notifications")
async def websocket_notifications(
    ws: WebSocket,
    token: str = "",
    db: DBSession = Depends(get_db),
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

    user = db.query(User).filter(User.id == user_id, User.is_active == True).first()
    if user is None:
        await ws.close(code=4001, reason="User not found or inactive")
        return

    manager: NotificationManager = get_manager()
    await manager.connect(ws, user_id=user.id, role=user.role)

    try:
        # Send initial connection confirmation
        await ws.send_json({
            "event": "connected",
            "data": {"user_id": user.id, "role": user.role},
        })

        # Keep connection alive — handle incoming (user pings)
        while True:
            data = await ws.receive_text()
            if data == "ping":
                await ws.send_json({"event": "pong"})
    except WebSocketDisconnect:
        pass
    finally:
        manager.disconnect(ws, user_id=user.id, role=user.role)
