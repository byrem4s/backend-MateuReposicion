from datetime import datetime

from app.db.database import (
    SessionLocal
)

from app.db.models.notification_model import (
    Notification
)


def create_notification(
    notification_type,
    title,
    message=None,
    severity="INFO",
    source="SYSTEM",
    execution_id=None,
    draft_id=None,
    risk_key=None,
    action_url=None,
    dedupe_key=None,
    details=None
):

    db = SessionLocal()

    try:

        if dedupe_key:

            existing = db.query(
                Notification
            ).filter(
                Notification.dedupe_key == dedupe_key
            ).first()

            if existing is not None:
                return existing

        notification = Notification(
            notification_type=notification_type,
            title=title,
            message=message,
            severity=severity,
            source=source,
            execution_id=execution_id,
            draft_id=draft_id,
            risk_key=risk_key,
            action_url=action_url,
            dedupe_key=dedupe_key,
            details=details or {}
        )

        db.add(
            notification
        )

        db.commit()

        db.refresh(
            notification
        )

        return notification

    finally:

        db.close()


def get_notifications(
    limit=50,
    unread_only=False,
    severity=None,
    notification_type=None
):

    db = SessionLocal()

    try:

        query = db.query(
            Notification
        )

        if unread_only:

            query = query.filter(
                Notification.is_read == False
            )

        if severity is not None:

            query = query.filter(
                Notification.severity == severity
            )

        if notification_type is not None:

            query = query.filter(
                Notification.notification_type == notification_type
            )

        return query.order_by(
            Notification.created_at.desc()
        ).limit(
            limit
        ).all()

    finally:

        db.close()


def get_notification_by_id(
    notification_id
):

    db = SessionLocal()

    try:

        return db.query(
            Notification
        ).filter(
            Notification.id == notification_id
        ).first()

    finally:

        db.close()


def get_unread_notifications_count():

    db = SessionLocal()

    try:

        return db.query(
            Notification
        ).filter(
            Notification.is_read == False
        ).count()

    finally:

        db.close()


def mark_notification_as_read(
    notification_id
):

    db = SessionLocal()

    try:

        notification = db.query(
            Notification
        ).filter(
            Notification.id == notification_id
        ).first()

        if notification is None:
            return None

        notification.is_read = True
        notification.read_at = datetime.utcnow()

        db.commit()

        db.refresh(
            notification
        )

        return notification

    finally:

        db.close()


def mark_all_notifications_as_read():

    db = SessionLocal()

    try:

        now = datetime.utcnow()

        notifications = db.query(
            Notification
        ).filter(
            Notification.is_read == False
        ).all()

        for notification in notifications:

            notification.is_read = True
            notification.read_at = now

        db.commit()

        return len(
            notifications
        )

    finally:

        db.close()