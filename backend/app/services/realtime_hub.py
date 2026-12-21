"""Authenticated per-user WebSocket notification hub for real-time delivery."""

import asyncio
from collections import defaultdict
from datetime import datetime
import json
import logging
import threading
from typing import Any
import uuid

from fastapi import WebSocket

logger = logging.getLogger(__name__)


def serialize_notification_event(notif: Any) -> dict[str, Any]:
    """Build a safe JSON-serializable real-time notification payload."""
    created = getattr(notif, "created_at", None)
    return {
        "event": "notification",
        "data": {
            "id": str(notif.id),
            "user_id": str(notif.user_id),
            "notification_type": notif.notification_type.value
            if hasattr(notif.notification_type, "value")
            else str(notif.notification_type),
            "title": notif.title,
            "message": notif.message,
            "is_read": bool(notif.is_read),
            "disaster_event_id": str(notif.disaster_event_id) if notif.disaster_event_id else None,
            "sos_request_id": str(notif.sos_request_id) if notif.sos_request_id else None,
            "rescue_assignment_id": str(notif.rescue_assignment_id) if notif.rescue_assignment_id else None,
            "created_at": created.isoformat() if isinstance(created, datetime) else None,
        },
    }


class NotificationHub:
    """In-process WebSocket connection manager scoped strictly by user_id."""

    def __init__(self) -> None:
        self._connections: dict[str, set[WebSocket]] = defaultdict(set)
        self._lock = threading.Lock()
        self._main_loop: asyncio.AbstractEventLoop | None = None

    def register_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._main_loop = loop

    async def connect(self, user_id: uuid.UUID, websocket: WebSocket) -> None:
        await websocket.accept()
        try:
            self._main_loop = asyncio.get_running_loop()
        except RuntimeError:
            pass
        key = str(user_id)
        with self._lock:
            self._connections[key].add(websocket)

    def disconnect(self, user_id: uuid.UUID, websocket: WebSocket) -> None:
        key = str(user_id)
        with self._lock:
            sockets = self._connections.get(key)
            if sockets:
                sockets.discard(websocket)
                if not sockets:
                    self._connections.pop(key, None)

    def active_connection_count(self, user_id: uuid.UUID | None = None) -> int:
        with self._lock:
            if user_id is not None:
                return len(self._connections.get(str(user_id), ()))
            return sum(len(s) for s in self._connections.values())

    async def send_to_user(self, user_id: uuid.UUID, payload: dict[str, Any]) -> int:
        key = str(user_id)
        with self._lock:
            targets = list(self._connections.get(key, ()))
        if not targets:
            return 0
        raw = json.dumps(payload, default=str)
        delivered = 0
        stale: list[WebSocket] = []
        for ws in targets:
            try:
                await ws.send_text(raw)
                delivered += 1
            except Exception:
                logger.debug("Removing disconnected WebSocket for user %s", key)
                stale.append(ws)
        for ws in stale:
            self.disconnect(user_id, ws)
        return delivered

    def publish_sync(self, user_id: uuid.UUID, payload: dict[str, Any]) -> None:
        """Schedule a notification push from synchronous SQLAlchemy service handlers."""
        loop = self._main_loop
        if loop is None or loop.is_closed():
            return
        with self._lock:
            if str(user_id) not in self._connections:
                return
        try:
            running = asyncio.get_running_loop()
        except RuntimeError:
            running = None
        try:
            if running is loop:
                loop.create_task(self.send_to_user(user_id, payload))
            else:
                asyncio.run_coroutine_threadsafe(self.send_to_user(user_id, payload), loop)
        except Exception as exc:
            logger.debug("Real-time publish skipped: %s", exc)


notification_hub = NotificationHub()
