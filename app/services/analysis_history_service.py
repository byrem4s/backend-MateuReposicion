from collections import defaultdict
from datetime import datetime

from app.db.repositories.analysis_snapshot_repository import (
    get_analysis_snapshots
)

from app.db.repositories.execution_repository import (
    get_execution_log_by_id
)

from app.db.repositories.export_snapshot_repository import (
    get_export_snapshots
)


def get_analysis_history(
    limit=50,
    date=None
):

    snapshots = get_analysis_snapshots(
        limit=limit
    )

    export_map = build_export_snapshot_map()

    items = []

    for snapshot in snapshots:

        item = build_history_item(
            snapshot=snapshot,
            export_map=export_map
        )

        if item is None:
            continue

        if date is not None and item["date"] != date:
            continue

        items.append(
            item
        )

    grouped = group_history_by_day(
        items
    )

    return {
        "summary": build_history_summary(
            items,
            grouped
        ),
        "days": grouped
    }


def build_history_item(
    snapshot,
    export_map
):

    execution_log = get_execution_log_by_id(
        execution_id=snapshot.execution_id
    )

    home_snapshot = snapshot.home_snapshot or {}

    summary = home_snapshot.get(
        "summary",
        {}
    )

    risks = home_snapshot.get(
        "risks",
        {}
    )

    created_at = snapshot.created_at

    if created_at is None:
        created_at = datetime.utcnow()

    reports = export_map.get(
        snapshot.execution_id
    )

    return {
        "execution_id": snapshot.execution_id,
        "status": (
            execution_log.status
            if execution_log is not None
            else "COMPLETED"
        ),
        "message": (
            execution_log.message
            if execution_log is not None
            else None
        ),
        "created_at": created_at,
        "finished_at": (
            execution_log.finished_at
            if execution_log is not None
            else None
        ),
        "duration_seconds": (
            execution_log.duration_seconds
            if execution_log is not None
            else None
        ),
        "date": created_at.date().isoformat(),
        "time": created_at.strftime("%H:%M"),
        "movements": safe_int(
            summary.get("movements")
        ),
        "detected_cases": safe_int(
            summary.get("detected_cases")
        ),
        "branches_with_risk": safe_int(
            summary.get("branches_with_risk")
        ),
        "coverage_rate": safe_optional_int(
            summary.get("coverage_rate")
        ),
        "critical": safe_int(
            risks.get("critical")
        ),
        "high": safe_int(
            risks.get("high")
        ),
        "medium": safe_int(
            risks.get("medium")
        ),
        "reports": reports
    }


def build_export_snapshot_map():

    snapshots = get_export_snapshots()

    export_map = {}

    for item in snapshots:

        if item.execution_id is None:
            continue

        export_map[item.execution_id] = {
            "analysis_report": item.analysis_report,
            "transfer_report": item.transfer_report,
            "analysis_file_name": item.analysis_file_name,
            "transfer_file_name": item.transfer_file_name
        }

    return export_map


def group_history_by_day(
    items
):

    grouped_map = defaultdict(
        list
    )

    for item in items:

        grouped_map[item["date"]].append(
            item
        )

    days = []

    for date, analyses in grouped_map.items():

        analyses_sorted = sorted(
            analyses,
            key=lambda item: item["created_at"],
            reverse=True
        )

        completed = sum(
            1
            for item in analyses_sorted
            if item["status"] == "COMPLETED"
        )

        failed = sum(
            1
            for item in analyses_sorted
            if item["status"] == "FAILED"
        )

        days.append(
            {
                "date": date,
                "total": len(
                    analyses_sorted
                ),
                "completed": completed,
                "failed": failed,
                "analyses": analyses_sorted
            }
        )

    return sorted(
        days,
        key=lambda item: item["date"],
        reverse=True
    )


def build_history_summary(
    items,
    grouped
):

    completed = sum(
        1
        for item in items
        if item["status"] == "COMPLETED"
    )

    failed = sum(
        1
        for item in items
        if item["status"] == "FAILED"
    )

    return {
        "total": len(
            items
        ),
        "completed": completed,
        "failed": failed,
        "days": len(
            grouped
        )
    }


def safe_int(
    value
):

    if value is None:
        return 0

    try:
        return int(
            float(
                value
            )
        )

    except (
        TypeError,
        ValueError
    ):
        return 0


def safe_optional_int(
    value
):

    if value is None:
        return None

    try:
        return int(
            float(
                value
            )
        )

    except (
        TypeError,
        ValueError
    ):
        return None