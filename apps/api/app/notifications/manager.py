from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from fastapi import WebSocket, WebSocketDisconnect


class NotificationManager:
    """Manages WebSocket connections and broadcasts notifications to users.

    - Admins receive ALL notifications.
    - Regular users receive only their own notifications.
    """

    def __init__(self) -> None:
        # user_id -> list of WebSocket connections
        self._connections: dict[str, list[WebSocket]] = {}
        # admin broadcast list
        self._admin_connections: list[WebSocket] = []

    async def connect(self, ws: WebSocket, user_id: str, role: str) -> None:
        await ws.accept()
        if role == "admin":
            self._admin_connections.append(ws)
        else:
            self._connections.setdefault(user_id, []).append(ws)

    def disconnect(self, ws: WebSocket, user_id: str, role: str) -> None:
        if role == "admin":
            if ws in self._admin_connections:
                self._admin_connections.remove(ws)
        else:
            conns = self._connections.get(user_id, [])
            if ws in conns:
                conns.remove(ws)
            if not conns:
                self._connections.pop(user_id, None)

    async def notify_user(
        self,
        user_id: str,
        event: str,
        data: dict[str, Any] | None = None,
        *,
        role: str = "user",
    ) -> None:
        """Send a notification to a specific user + all admins.

        If the target user is an admin, the notification is delivered
        only via the admin broadcast to avoid duplicates.
        """
        payload = json.dumps({
            "event": event,
            "data": data or {},
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })

        # Admins receive the notification only via admin broadcast
        if role != "admin":
            for ws in self._connections.get(user_id, []):
                try:
                    await ws.send_text(payload)
                except Exception:
                    pass

        # Broadcast to all connected admins
        for ws in self._admin_connections:
            try:
                await ws.send_text(payload)
            except Exception:
                pass

    async def broadcast_admin(self, event: str, data: dict[str, Any] | None = None) -> None:
        """Broadcast a notification to all connected admins."""
        payload = json.dumps({
            "event": event,
            "data": data or {},
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })
        for ws in self._admin_connections[:]:
            try:
                await ws.send_text(payload)
            except Exception:
                pass

    async def broadcast_all(self, event: str, data: dict[str, Any] | None = None) -> None:
        """Broadcast a notification to ALL connected users."""
        payload = json.dumps({
            "event": event,
            "data": data or {},
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })
        all_connections = list(self._admin_connections)
        for conns in self._connections.values():
            all_connections.extend(conns)
        for ws in all_connections:
            try:
                await ws.send_text(payload)
            except Exception:
                pass

    @property
    def active_connections_count(self) -> int:
        return len(self._admin_connections) + sum(
            len(conns) for conns in self._connections.values()
        )


# Singleton
_manager: NotificationManager | None = None


def get_manager() -> NotificationManager:
    global _manager
    if _manager is None:
        _manager = NotificationManager()
    return _manager
