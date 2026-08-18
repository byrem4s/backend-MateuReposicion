from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, get_db
from app.api.schemas.v2_notification_schema import (
    NotificationPreferenceSchema,
    NotificationPreferenceUpdateSchema,
    UnreadNotificationCountSchema,
    UserNotificationSchema,
)
from app.api.schemas.pagination_schema import PageSchema, page_payload
from app.db.models.v2_model import UserNotificationV2, UserV2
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


@router.get("/page", response_model=PageSchema[UserNotificationSchema])
def notifications_page(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=30, ge=1, le=100),
    search: str | None = Query(default=None, max_length=120),
    unread_only: bool = Query(default=False),
    severity: str | None = Query(default=None),
    notification_type: str | None = Query(default=None),
    actor: UserV2 = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(UserNotificationV2).filter(
        UserNotificationV2.user_id == actor.id
    )
    if unread_only:
        query = query.filter(UserNotificationV2.is_read.is_(False))
    if severity:
        query = query.filter(
            UserNotificationV2.severity == severity.strip().upper()
        )
    if notification_type:
        query = query.filter(
            UserNotificationV2.notification_type == notification_type.strip().upper()
        )
    normalized_search = (search or "").strip()
    if normalized_search:
        pattern = f"%{normalized_search}%"
        query = query.filter(or_(
            UserNotificationV2.title.ilike(pattern),
            UserNotificationV2.message.ilike(pattern),
        ))
    total = query.count()
    rows = query.order_by(UserNotificationV2.created_at.desc()).offset(
        (page - 1) * page_size
    ).limit(page_size).all()
    return page_payload(
        [serialize_notification(item) for item in rows],
        page=page, page_size=page_size, total=total,
    )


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
