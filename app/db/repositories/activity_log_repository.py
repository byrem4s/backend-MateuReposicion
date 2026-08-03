from app.db.database import (
    SessionLocal
)

from app.db.models.activity_log_model import (
    ActivityLog
)


def create_activity_log(
    event_type,
    title,
    description=None,
    status="INFO",
    severity="INFO",
    source="SYSTEM",
    execution_id=None,
    draft_id=None,
    row_id=None,
    details=None
):

    db = SessionLocal()

    try:

        activity = ActivityLog(
            event_type=event_type,
            title=title,
            description=description,
            status=status,
            severity=severity,
            source=source,
            execution_id=execution_id,
            draft_id=draft_id,
            row_id=row_id,
            details=details or {}
        )

        db.add(
            activity
        )

        db.commit()

        db.refresh(
            activity
        )

        return activity

    finally:

        db.close()


def get_activity_logs(
    limit=100,
    execution_id=None,
    event_type=None
):

    db = SessionLocal()

    try:

        query = db.query(
            ActivityLog
        )

        if execution_id is not None:

            query = query.filter(
                ActivityLog.execution_id == execution_id
            )

        if event_type is not None:

            query = query.filter(
                ActivityLog.event_type == event_type
            )

        return query.order_by(
            ActivityLog.created_at.desc()
        ).limit(
            limit
        ).all()

    finally:

        db.close()