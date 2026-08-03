from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, get_db
from app.api.schemas.v2_notification_schema import (
    NotificationPreferenceSchema,
    NotificationPreferenceUpdateSchema,
    UnreadNotificationCountSchema,
    UserNotificationSchema,
)
from app.db.models.v2_model import UserV2
from app.services.v2_notification_service import (
    list_preferences,
    list_notifications,
    mark_all_read,
    mark_notification_read,
    serialize_notification,
    unread_count,
    update_preference,
)


router = APIRouter(prefix="/v2/notifications", tags=["V2 Notifications"])


@router.get(
    "/preferences",
    response_model=list[NotificationPreferenceSchema],
)
def preferences(
    actor: UserV2 = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return list_preferences(db, actor=actor)


@router.put(
    "/preferences/{notification_type}",
    response_model=NotificationPreferenceSchema,
)
def change_preference(
    notification_type: str,
    payload: NotificationPreferenceUpdateSchema,
    actor: UserV2 = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return update_preference(
            db,
            actor=actor,
            notification_type=notification_type,
            enabled=payload.enabled,
        )
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@router.get("", response_model=list[UserNotificationSchema])
def notifications(
    unread_only: bool = Query(default=False),
    limit: int = Query(default=100, ge=1, le=200),
    actor: UserV2 = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return [
        serialize_notification(item)
        for item in list_notifications(
            db,
            actor=actor,
            unread_only=unread_only,
            limit=limit,
        )
    ]


@router.get(
    "/unread-count",
    response_model=UnreadNotificationCountSchema,
)
def notification_count(
    actor: UserV2 = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return {"count": unread_count(db, actor=actor)}


@router.put("/{notification_id}/read", response_model=UserNotificationSchema)
def read_notification(
    notification_id: int,
    actor: UserV2 = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return serialize_notification(
            mark_notification_read(
                db,
                actor=actor,
                notification_id=notification_id,
            )
        )
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@router.put("/read-all", status_code=204)
def read_all_notifications(
    actor: UserV2 = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    mark_all_read(db, actor=actor)
