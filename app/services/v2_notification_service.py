from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.core.authorization import UserRole
from app.db.models.v2_model import (
    UserNotificationPreferenceV2,
    UserNotificationV2,
    UserV2,
)


MANAGEMENT_ROLES = {
    UserRole.SYSTEM_OWNER.value,
    UserRole.COMPANY_ADMIN.value,
}

NOTIFICATION_TYPES = {
    "PASSWORD_RESET_REQUESTED": "Solicitud de restablecimiento de contraseña",
    "SALES_REQUESTED": "Solicitud de carga de ventas",
    "SALES_UPLOADED": "Ventas cargadas",
    "PREPARATION_REQUESTED": "F8 recibido para preparar",
    "INCOMING_TRANSFER": "Producto asignado para recibir",
    "BATCH_DISTRIBUTED": "F8 distribuido",
    "CUSTOMER_REQUESTED": "Pedido inmediato recibido",
    "CUSTOMER_REQUEST_APPROVED": "Pedido inmediato aprobado",
    "CUSTOMER_REQUEST_REJECTED": "Pedido inmediato rechazado",
    "CUSTOMER_REQUEST_DISPATCHED": "Pedido inmediato despachado",
    "CUSTOMER_REQUEST_RECEIVED": "Pedido inmediato recibido",
}


def create_notification(
    db: Session,
    *,
    user_id: int,
    notification_type: str,
    title: str,
    message: str,
    severity: str = "INFO",
    batch_id: int | None = None,
    transfer_id: int | None = None,
    dedupe_key: str | None = None,
) -> UserNotificationV2 | None:
    preference = (
        db.query(UserNotificationPreferenceV2)
        .filter(
            UserNotificationPreferenceV2.user_id == user_id,
            UserNotificationPreferenceV2.notification_type
            == notification_type,
        )
        .first()
    )
    if preference is not None and not preference.enabled:
        return None
    if dedupe_key:
        existing = (
            db.query(UserNotificationV2)
            .filter(UserNotificationV2.dedupe_key == dedupe_key)
            .first()
        )
        if existing is not None:
            return existing
    notification = UserNotificationV2(
        user_id=user_id,
        notification_type=notification_type,
        title=title,
        message=message,
        severity=severity,
        batch_id=batch_id,
        transfer_id=transfer_id,
        dedupe_key=dedupe_key,
    )
    db.add(notification)
    db.flush()
    return notification


def notify_branch_managers(
    db: Session,
    *,
    branch_id: int,
    notification_type: str,
    title: str,
    message: str,
    batch_id: int | None = None,
    transfer_id: int | None = None,
    dedupe_suffix: str,
) -> int:
    users = (
        db.query(UserV2)
        .filter(
            UserV2.active.is_(True),
            UserV2.role == UserRole.BRANCH_MANAGER.value,
            UserV2.branch_id == branch_id,
        )
        .all()
    )
    for user in users:
        create_notification(
            db,
            user_id=user.id,
            notification_type=notification_type,
            title=title,
            message=message,
            batch_id=batch_id,
            transfer_id=transfer_id,
            dedupe_key=f"{dedupe_suffix}:user:{user.id}",
        )
    return len(users)


def notify_roles(
    db: Session,
    *,
    roles: set[str],
    notification_type: str,
    title: str,
    message: str,
    severity: str = "INFO",
    batch_id: int | None = None,
    transfer_id: int | None = None,
    dedupe_suffix: str,
) -> int:
    users = (
        db.query(UserV2)
        .filter(
            UserV2.active.is_(True),
            UserV2.role.in_(roles),
        )
        .all()
    )
    for user in users:
        create_notification(
            db,
            user_id=user.id,
            notification_type=notification_type,
            title=title,
            message=message,
            severity=severity,
            batch_id=batch_id,
            transfer_id=transfer_id,
            dedupe_key=f"{dedupe_suffix}:user:{user.id}",
        )
    return len(users)


def list_notifications(
    db: Session,
    *,
    actor: UserV2,
    unread_only: bool = False,
    limit: int = 100,
) -> list[UserNotificationV2]:
    query = db.query(UserNotificationV2).filter(
        UserNotificationV2.user_id == actor.id
    )
    if unread_only:
        query = query.filter(UserNotificationV2.is_read.is_(False))
    return (
        query.order_by(UserNotificationV2.created_at.desc())
        .limit(min(max(limit, 1), 200))
        .all()
    )


def unread_count(db: Session, *, actor: UserV2) -> int:
    return (
        db.query(UserNotificationV2)
        .filter(
            UserNotificationV2.user_id == actor.id,
            UserNotificationV2.is_read.is_(False),
        )
        .count()
    )


def mark_notification_read(
    db: Session,
    *,
    actor: UserV2,
    notification_id: int,
) -> UserNotificationV2:
    notification = (
        db.query(UserNotificationV2)
        .filter(
            UserNotificationV2.id == notification_id,
            UserNotificationV2.user_id == actor.id,
        )
        .first()
    )
    if notification is None:
        raise LookupError("Notificación inexistente")
    if not notification.is_read:
        notification.is_read = True
        notification.read_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(notification)
    return notification


def mark_all_read(db: Session, *, actor: UserV2) -> None:
    now = datetime.now(timezone.utc)
    (
        db.query(UserNotificationV2)
        .filter(
            UserNotificationV2.user_id == actor.id,
            UserNotificationV2.is_read.is_(False),
        )
        .update(
            {
                UserNotificationV2.is_read: True,
                UserNotificationV2.read_at: now,
            },
            synchronize_session=False,
        )
    )
    db.commit()


def serialize_notification(notification: UserNotificationV2) -> dict:
    return {
        "id": notification.id,
        "notification_type": notification.notification_type,
        "title": notification.title,
        "message": notification.message,
        "severity": notification.severity,
        "batch_id": notification.batch_id,
        "transfer_id": notification.transfer_id,
        "is_read": notification.is_read,
        "read_at": notification.read_at,
        "created_at": notification.created_at,
    }


def list_preferences(db: Session, *, actor: UserV2) -> list[dict]:
    stored = {
        row.notification_type: row.enabled
        for row in db.query(UserNotificationPreferenceV2)
        .filter(UserNotificationPreferenceV2.user_id == actor.id)
        .all()
    }
    return [
        {
            "notification_type": notification_type,
            "title": title,
            "enabled": stored.get(notification_type, True),
        }
        for notification_type, title in NOTIFICATION_TYPES.items()
    ]


def update_preference(
    db: Session,
    *,
    actor: UserV2,
    notification_type: str,
    enabled: bool,
) -> dict:
    notification_type = notification_type.strip().upper()
    if notification_type not in NOTIFICATION_TYPES:
        raise LookupError("Tipo de notificación inexistente")
    row = (
        db.query(UserNotificationPreferenceV2)
        .filter(
            UserNotificationPreferenceV2.user_id == actor.id,
            UserNotificationPreferenceV2.notification_type
            == notification_type,
        )
        .first()
    )
    if row is None:
        row = UserNotificationPreferenceV2(
            user_id=actor.id,
            notification_type=notification_type,
        )
        db.add(row)
    row.enabled = enabled
    db.commit()
    return {
        "notification_type": notification_type,
        "title": NOTIFICATION_TYPES[notification_type],
        "enabled": row.enabled,
    }
