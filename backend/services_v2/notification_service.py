"""Real-time notification persistence and Server-Sent Events (SSE) broadcaster."""

from __future__ import annotations

import asyncio
import json
from typing import Any, Optional

from sqlalchemy.orm import Session

from backend.models import Notification


class NotificationHub:
    """In-process pub/sub hub for SSE real-time notifications."""

    def __init__(self) -> None:
        self._subscribers: set[asyncio.Queue[dict[str, Any]]] = set()

    def subscribe(self) -> asyncio.Queue[dict[str, Any]]:
        q: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=50)
        self._subscribers.add(q)
        return q

    def unsubscribe(self, q: asyncio.Queue[dict[str, Any]]) -> None:
        self._subscribers.discard(q)

    def publish(self, payload: dict[str, Any]) -> None:
        for q in list(self._subscribers):
            try:
                q.put_nowait(payload)
            except asyncio.QueueFull:
                pass


notification_hub = NotificationHub()


def create_notification(
    db: Session,
    title: str,
    message: str,
    event_type: str,
    complaint_id: Optional[str] = None,
    user_id: Optional[int] = None,
    target_role: Optional[str] = None,
) -> Notification:
    notif = Notification(
        user_id=user_id,
        target_role=target_role,
        complaint_id=complaint_id,
        title=title,
        message=message,
        event_type=event_type,
        is_read=False,
    )
    db.add(notif)
    db.flush()

    notification_hub.publish(
        {
            "id": notif.id,
            "user_id": user_id,
            "target_role": target_role,
            "complaint_id": complaint_id,
            "title": title,
            "message": message,
            "event_type": event_type,
            "created_at": notif.created_at.isoformat(),
        }
    )
    return notif


def format_sse(data: dict[str, Any], event: str = "notification") -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"
