from app.db.repositories.analysis_snapshot_repository import (
    get_analysis_snapshots
)


def get_all_branch_health_history(
    limit=30
):

    snapshots = get_analysis_snapshots(
        limit=limit
    )

    history = []

    for snapshot in snapshots:

        branches = extract_branches_from_snapshot(
            snapshot
        )

        for branch in branches:

            history.append(
                build_branch_health_point(
                    snapshot=snapshot,
                    branch=branch
                )
            )

    return history


def get_branch_health_history(
    branch_id,
    limit=30
):

    snapshots = get_analysis_snapshots(
        limit=limit
    )

    history = []

    for snapshot in snapshots:

        branches = extract_branches_from_snapshot(
            snapshot
        )

        for branch in branches:

            if str(branch.get("id")) == str(branch_id):

                history.append(
                    build_branch_health_point(
                        snapshot=snapshot,
                        branch=branch
                    )
                )

    return history


def get_latest_branch_health_comparison(
    branch_id
):

    snapshots = get_analysis_snapshots(
        limit=2
    )

    if not snapshots:

        return None

    current_snapshot = snapshots[0]
    previous_snapshot = snapshots[1] if len(snapshots) > 1 else None

    current_branch = find_branch_in_snapshot(
        snapshot=current_snapshot,
        branch_id=branch_id
    )

    if current_branch is None:
        return None

    previous_branch = (
        find_branch_in_snapshot(
            snapshot=previous_snapshot,
            branch_id=branch_id
        )
        if previous_snapshot is not None
        else None
    )

    current_health = safe_number(
        current_branch.get("health")
    )

    previous_health = (
        safe_number(
            previous_branch.get("health")
        )
        if previous_branch is not None
        else None
    )

    difference = calculate_difference(
        current_health,
        previous_health
    )

    trend = calculate_trend(
        difference
    )

    impact = calculate_impact(
        difference
    )

    return {
        "branch_id": str(current_branch.get("id")),
        "branch": current_branch.get("branch", ""),
        "current_execution_id": current_snapshot.execution_id,
        "previous_execution_id": (
            previous_snapshot.execution_id
            if previous_snapshot is not None
            else None
        ),
        "current_health": current_health,
        "previous_health": previous_health,
        "difference": difference,
        "trend": trend,
        "impact": impact
    }


def extract_branches_from_snapshot(
    snapshot
):

    if snapshot is None:
        return []

    branches_snapshot = snapshot.branches_snapshot or {}

    return branches_snapshot.get(
        "ranking",
        []
    )


def find_branch_in_snapshot(
    snapshot,
    branch_id
):

    if snapshot is None:
        return None

    branches = extract_branches_from_snapshot(
        snapshot
    )

    for branch in branches:

        if str(branch.get("id")) == str(branch_id):
            return branch

    return None


def build_branch_health_point(
    snapshot,
    branch
):

    issues = branch.get(
        "issues",
        {}
    ) or {}

    return {
        "execution_id": snapshot.execution_id,
        "created_at": snapshot.created_at,
        "branch_id": str(
            branch.get("id")
        ),
        "branch": branch.get(
            "branch",
            ""
        ),
        "health": safe_number(
            branch.get("health")
        ) or 0,
        "risk_level": branch.get(
            "risk_level",
            ""
        ),
        "break_risk": int(
            issues.get("break_risk", 0) or 0
        ),
        "no_rotation": int(
            issues.get("no_rotation", 0) or 0
        ),
        "overstock": int(
            issues.get("overstock", 0) or 0
        ),
        "incomplete_curve": int(
            issues.get("incomplete_curve", 0) or 0
        ),
        "total_cases": int(
            branch.get("total_cases", 0) or 0
        )
    }


def safe_number(
    value
):

    if value is None:
        return None

    try:

        return float(
            value
        )

    except (
        TypeError,
        ValueError
    ):

        return None


def calculate_difference(
    current,
    previous
):

    if current is None or previous is None:
        return None

    return round(
        current - previous,
        2
    )


def calculate_trend(
    difference
):

    if difference is None:
        return "NO_DATA"

    if difference > 0:
        return "UP"

    if difference < 0:
        return "DOWN"

    return "STABLE"


def calculate_impact(
    difference
):

    if difference is None:
        return "NO_DATA"

    if difference > 0:
        return "POSITIVE"

    if difference < 0:
        return "NEGATIVE"

    return "NEUTRAL"