from typing import Optional

from fastapi import APIRouter, HTTPException, Query

from app.api.responses.base_response import (
    ApiResponse
)

from app.api.schemas.notification_schema import (
    MarkAllNotificationsReadSchema,
    NotificationSchema,
    NotificationsResponseSchema,
    NotificationUnreadCountSchema
)

from app.services.notification_service import (
    get_notifications_dashboard,
    get_unread_count,
    read_all_notifications,
    read_notification
)


router = APIRouter(
    prefix="/notifications",
    tags=["Notifications"]
)


@router.get("")
def notifications(
    limit: int = Query(
        default=50,
        ge=1,
        le=200
    ),
    unread_only: bool = False,
    severity: Optional[str] = None,
    notification_type: Optional[str] = None
):

    data = get_notifications_dashboard(
        limit=limit,
        unread_only=unread_only,
        severity=severity,
        notification_type=notification_type
    )

    return ApiResponse(
        status="SUCCESS",
        data=NotificationsResponseSchema(
            **data
        )
    )


@router.get("/unread-count")
def unread_count():

    data = get_unread_count()

    return ApiResponse(
        status="SUCCESS",
        data=NotificationUnreadCountSchema(
            **data
        )
    )


@router.put("/{notification_id}/read")
def mark_read(
    notification_id: int
):

    notification = read_notification(
        notification_id=notification_id
    )

    if notification is None:

        raise HTTPException(
            status_code=404,
            detail="Notification not found"
        )

    return ApiResponse(
        status="SUCCESS",
        data=NotificationSchema(
            **notification
        )
    )


@router.put("/read-all")
def mark_all_read():

    data = read_all_notifications()

    return ApiResponse(
        status="SUCCESS",
        data=MarkAllNotificationsReadSchema(
            **data
        )
    )