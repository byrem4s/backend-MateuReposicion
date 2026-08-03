from datetime import datetime

from app.db.repositories.activity_log_repository import (
    create_activity_log,
    get_activity_logs
)


EVENT_PIPELINE_RECEIVED = "PIPELINE_RECEIVED"
EVENT_PIPELINE_VALIDATING = "PIPELINE_VALIDATING"
EVENT_PIPELINE_PROCESSING = "PIPELINE_PROCESSING"
EVENT_REPORTS_GENERATED = "REPORTS_GENERATED"
EVENT_PIPELINE_COMPLETED = "PIPELINE_COMPLETED"
EVENT_PIPELINE_FAILED = "PIPELINE_FAILED"

EVENT_F8_DRAFT_CREATED = "F8_DRAFT_CREATED"
EVENT_F8_ROW_ADDED = "F8_ROW_ADDED"
EVENT_F8_ROW_UPDATED = "F8_ROW_UPDATED"
EVENT_F8_ROW_DELETED = "F8_ROW_DELETED"
EVENT_F8_CONFIRMED = "F8_CONFIRMED"


HOME_IMPORTANT_EVENT_TYPES = {
    EVENT_PIPELINE_COMPLETED,
    EVENT_PIPELINE_FAILED,
    EVENT_REPORTS_GENERATED,
    EVENT_F8_DRAFT_CREATED,
    EVENT_F8_ROW_ADDED,
    EVENT_F8_ROW_UPDATED,
    EVENT_F8_ROW_DELETED,
    EVENT_F8_CONFIRMED
}


def log_activity(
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

    return create_activity_log(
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


def get_operational_activity_dashboard(
    limit=100,
    execution_id=None
):

    logs = get_activity_logs(
        limit=limit,
        execution_id=execution_id
    )

    activities = [
        normalize_activity_log(
            log
        )
        for log in logs
    ]

    return {
        "summary": build_activity_summary(
            activities
        ),
        "activities": activities
    }


def get_recent_home_activity(
    limit=4,
    execution_id=None
):

    logs = get_activity_logs(
        limit=50,
        execution_id=execution_id
    )

    activities = []

    for log in logs:

        if log.event_type not in HOME_IMPORTANT_EVENT_TYPES:
            continue

        activity = normalize_activity_log(
            log
        )

        activities.append(
            {
                "id": activity["id"],
                "event_type": activity["event_type"],
                "status": activity["status"],
                "severity": activity["severity"],
                "source": activity["source"],
                "title": activity["title"],
                "description": activity["description"],
                "execution_id": activity["execution_id"],
                "draft_id": activity["draft_id"],
                "row_id": activity["row_id"],
                "created_at": activity["created_at"],
                "time": activity["time"]
            }
        )

        if len(activities) >= limit:
            break

    return activities


def build_activity_summary(
    activities
):

    total = len(
        activities
    )

    completed = sum(
        1
        for item in activities
        if item["status"] == "COMPLETED"
    )

    failed = sum(
        1
        for item in activities
        if item["status"] == "FAILED"
    )

    warnings = sum(
        1
        for item in activities
        if item["severity"] == "WARNING"
    )

    f8_events = sum(
        1
        for item in activities
        if item["event_type"].startswith("F8_")
    )

    pipeline_events = sum(
        1
        for item in activities
        if item["event_type"].startswith("PIPELINE_")
    )

    report_events = sum(
        1
        for item in activities
        if item["event_type"] == EVENT_REPORTS_GENERATED
    )

    return {
        "total": total,
        "completed": completed,
        "failed": failed,
        "warnings": warnings,
        "pipeline_events": pipeline_events,
        "f8_events": f8_events,
        "report_events": report_events
    }


def normalize_activity_log(
    log
):

    return {
        "id": str(
            log.id
        ),
        "event_type": log.event_type,
        "status": log.status,
        "severity": log.severity,
        "source": log.source,
        "title": log.title,
        "description": log.description or "",
        "execution_id": log.execution_id,
        "draft_id": log.draft_id,
        "row_id": log.row_id,
        "details": log.details or {},
        "created_at": log.created_at,
        "time": format_activity_time(
            log.created_at
        )
    }


def format_activity_time(
    value
):

    if value is None:
        return "-"

    now = datetime.utcnow()

    difference = now - value

    seconds = int(
        difference.total_seconds()
    )

    if seconds < 60:
        return "Ahora"

    minutes = seconds // 60

    if minutes < 60:
        return f"Hace {minutes} min"

    hours = minutes // 60

    if hours < 24:
        return f"Hace {hours} h"

    days = hours // 24

    return f"Hace {days} d"