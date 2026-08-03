from app.db.repositories.analysis_snapshot_repository import (
    get_analysis_snapshots
)


KPI_DEFINITIONS = {
    "movements": {
        "label": "Unidades a mover",
        "higher_is_better": False
    },
    "completed_replenishments": {
        "label": "Reposiciones completas",
        "higher_is_better": True
    },
    "partial_replenishments": {
        "label": "Reposiciones parciales",
        "higher_is_better": False
    },
    "without_replenishment": {
        "label": "Sin reposición",
        "higher_is_better": False
    },
    "suggested_units": {
        "label": "Unidades sugeridas",
        "higher_is_better": None
    },
    "covered_units": {
        "label": "Unidades cubiertas",
        "higher_is_better": True
    },
    "pending_units": {
        "label": "Unidades pendientes",
        "higher_is_better": False
    },
    "coverage_rate": {
        "label": "Cobertura general",
        "higher_is_better": True
    },
    "detected_cases": {
        "label": "Necesidades detectadas",
        "higher_is_better": None
    },
    "branches_with_risk": {
        "label": "Sucursales con riesgo",
        "higher_is_better": False
    }
}


def get_kpi_history(
    limit=30
):

    snapshots = get_analysis_snapshots(
        limit=limit
    )

    history = []

    for snapshot in snapshots:

        summary = extract_summary_from_snapshot(
            snapshot
        )

        history.append({
            "execution_id": snapshot.execution_id,
            "created_at": snapshot.created_at,
            "kpis": summary
        })

    return history


def get_latest_kpi_comparison():

    snapshots = get_analysis_snapshots(
        limit=2
    )

    if not snapshots:

        return {
            "current_execution_id": None,
            "previous_execution_id": None,
            "current_created_at": None,
            "previous_created_at": None,
            "kpis": []
        }

    current_snapshot = snapshots[0]
    previous_snapshot = snapshots[1] if len(snapshots) > 1 else None

    current_summary = extract_summary_from_snapshot(
        current_snapshot
    )

    previous_summary = (
        extract_summary_from_snapshot(
            previous_snapshot
        )
        if previous_snapshot is not None
        else {}
    )

    comparison_items = []

    for key, definition in KPI_DEFINITIONS.items():

        current_value = safe_number(
            current_summary.get(
                key
            )
        )

        previous_value = safe_number(
            previous_summary.get(
                key
            )
        )

        difference = calculate_difference(
            current_value,
            previous_value
        )

        change_percentage = calculate_change_percentage(
            current_value,
            previous_value
        )

        trend = calculate_trend(
            difference
        )

        impact = calculate_impact(
            difference=difference,
            higher_is_better=definition["higher_is_better"]
        )

        comparison_items.append({
            "key": key,
            "label": definition["label"],
            "current": current_value,
            "previous": previous_value,
            "difference": difference,
            "change_percentage": change_percentage,
            "trend": trend,
            "impact": impact
        })

    return {
        "current_execution_id": current_snapshot.execution_id,
        "previous_execution_id": (
            previous_snapshot.execution_id
            if previous_snapshot is not None
            else None
        ),
        "current_created_at": current_snapshot.created_at,
        "previous_created_at": (
            previous_snapshot.created_at
            if previous_snapshot is not None
            else None
        ),
        "kpis": comparison_items
    }


def extract_summary_from_snapshot(
    snapshot
):

    if snapshot is None:
        return {}

    home_snapshot = snapshot.home_snapshot or {}

    summary = home_snapshot.get(
        "summary",
        {}
    )

    clean_summary = {}

    for key in KPI_DEFINITIONS.keys():

        value = safe_number(
            summary.get(
                key
            )
        )

        if value is not None:
            clean_summary[key] = value

    return clean_summary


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


def calculate_change_percentage(
    current,
    previous
):

    if current is None or previous is None:
        return None

    if previous == 0:
        return None

    return round(
        ((current - previous) / previous) * 100,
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
    difference,
    higher_is_better
):

    if difference is None:
        return "NO_DATA"

    if higher_is_better is None:
        return "NEUTRAL"

    if difference == 0:
        return "NEUTRAL"

    if higher_is_better is True:

        return (
            "POSITIVE"
            if difference > 0
            else "NEGATIVE"
        )

    return (
        "POSITIVE"
        if difference < 0
        else "NEGATIVE"
    )