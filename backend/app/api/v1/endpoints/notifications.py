import uuid

from fastapi import APIRouter, Depends, Query, WebSocket, WebSocketDisconnect, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.permissions import get_current_user
from app.core.security import TokenValidationError, authenticate_token_against_db
from app.database.connection import get_db
from app.models import User
from app.schemas.rescue_assignment import NotificationMarkAllResponse, NotificationRead
from app.services import notification_service
from app.services.realtime_hub import notification_hub

router = APIRouter()


@router.get(
    "/unread-count",
    summary="Return unread notification count for the authenticated user",
)
def get_unread_count(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, int]:
    items = notification_service.list_user_notifications(
        db,
        current_user=current_user,
        unread_only=True,
    )
    return {"unread_count": len(items)}


@router.websocket("/ws")
async def notifications_websocket(
    websocket: WebSocket,
    db: Session = Depends(get_db),
) -> None:
    """Authenticated real-time notification stream scoped strictly to the connected user."""
    settings_provider = websocket.app.dependency_overrides.get(get_settings, get_settings)
    settings = settings_provider()

    token = (
        websocket.cookies.get(settings.access_cookie_name)
        or websocket.query_params.get("token")
    )
    if not token:
        auth_hdr = websocket.headers.get("authorization", "")
        if auth_hdr.lower().startswith("bearer "):
            token = auth_hdr[7:].strip()

    if not token:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Authentication required")
        return

    try:
        user, _payload = authenticate_token_against_db(token, db, settings)
    except TokenValidationError:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Invalid or expired token")
        return

    await notification_hub.connect(user.id, websocket)
    try:
        await websocket.send_json(
            {
                "event": "connected",
                "user_id": str(user.id),
                "role": user.role.value,
            }
        )
        while True:
            incoming = await websocket.receive_text()
            if incoming.strip().lower() == "ping":
                await websocket.send_json({"event": "pong"})
    except WebSocketDisconnect:
        pass
    finally:
        notification_hub.disconnect(user.id, websocket)


@router.get(
    "",
    response_model=list[NotificationRead],
    summary="List notifications belonging to the authenticated user",
)
def list_notifications(
    unread_only: bool = Query(default=False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[NotificationRead]:
    items = notification_service.list_user_notifications(
        db,
        current_user=current_user,
        unread_only=unread_only,
    )
    return [NotificationRead.model_validate(item) for item in items]


@router.patch(
    "/{notification_id}/read",
    response_model=NotificationRead,
    summary="Mark one of the current user's notifications as read",
)
def mark_read(
    notification_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NotificationRead:
    item = notification_service.mark_notification_read(
        db,
        notification_id=notification_id,
        current_user=current_user,
    )
    return NotificationRead.model_validate(item)


@router.post(
    "/read-all",
    response_model=NotificationMarkAllResponse,
    summary="Mark all unread notifications for the current user as read",
)
def mark_all_read(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NotificationMarkAllResponse:
    updated_count = notification_service.mark_all_notifications_read(
        db,
        current_user=current_user,
    )
    return NotificationMarkAllResponse(updated_count=updated_count)
