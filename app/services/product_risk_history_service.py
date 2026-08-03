import re

from app.db.repositories.analysis_snapshot_repository import (
    get_analysis_snapshots
)


def get_product_risk_history(
    limit=30
):

    snapshots = get_analysis_snapshots(
        limit=limit
    )

    history = []

    for snapshot in snapshots:

        risks = extract_risks_from_snapshot(
            snapshot
        )

        for risk in risks:

            history.append(
                build_risk_history_point(
                    snapshot=snapshot,
                    risk=risk
                )
            )

    return history


def get_product_risk_history_by_branch(
    branch_id,
    limit=30
):

    history = get_product_risk_history(
        limit=limit
    )

    return [
        item
        for item in history
        if str(item.get("branch_id")) == str(branch_id)
    ]


def get_product_risk_history_by_key(
    risk_key,
    limit=30
):

    history = get_product_risk_history(
        limit=limit
    )

    return [
        item
        for item in history
        if item.get("risk_key") == risk_key
    ]


def get_latest_product_risk_comparison(
    risk_key
):

    snapshots = get_analysis_snapshots(
        limit=2
    )

    if not snapshots:
        return None

    current_snapshot = snapshots[0]
    previous_snapshot = snapshots[1] if len(snapshots) > 1 else None

    current_risk = find_risk_in_snapshot(
        snapshot=current_snapshot,
        risk_key=risk_key
    )

    if current_risk is None:
        return None

    previous_risk = (
        find_risk_in_snapshot(
            snapshot=previous_snapshot,
            risk_key=risk_key
        )
        if previous_snapshot is not None
        else None
    )

    current_point = build_risk_history_point(
        snapshot=current_snapshot,
        risk=current_risk
    )

    previous_point = (
        build_risk_history_point(
            snapshot=previous_snapshot,
            risk=previous_risk
        )
        if previous_risk is not None
        else None
    )

    return build_risk_comparison(
        current_point=current_point,
        previous_point=previous_point
    )


def extract_risks_from_snapshot(
    snapshot
):

    if snapshot is None:
        return []

    alerts_snapshot = snapshot.alerts_snapshot or {}

    alerts = alerts_snapshot.get(
        "alerts",
        []
    )

    normalized_risks = []

    for alert in alerts:

        normalized = normalize_alert_risk(
            alert
        )

        if normalized is not None:
            normalized_risks.append(
                normalized
            )

    return normalized_risks


def find_risk_in_snapshot(
    snapshot,
    risk_key
):

    risks = extract_risks_from_snapshot(
        snapshot
    )

    for risk in risks:

        if risk.get("risk_key") == risk_key:
            return risk

    return None


def normalize_alert_risk(
    alert
):

    branch = str(
        alert.get("branch", "")
    )

    branch_id = (
        alert.get("branch_id")
        or alert.get("branchCode")
        or alert.get("branch_code")
    )

    product_code = (
        alert.get("product_code")
        or alert.get("barcode")
        or alert.get("code")
        or extract_product_code_from_title(
            alert.get("title", "")
        )
    )

    size = (
        alert.get("size")
        or alert.get("talle")
        or extract_size_from_title(
            alert.get("title", "")
        )
    )

    if product_code is None or size is None:
        return None

    product_code = str(
        product_code
    )

    size = str(
        size
    )

    needed = safe_int(
        alert.get("needed")
    )

    raw_replenished = first_not_none(
        alert.get("replenished"),
        alert.get("covered_units")
    )

    raw_residual = first_not_none(
        alert.get("residual_need"),
        alert.get("pending_units")
    )

    if raw_replenished is None and raw_residual is not None:
        raw_replenished = max(
            needed - safe_int(raw_residual),
            0
        )

    replenished = safe_int(
        raw_replenished
    )

    if raw_residual is None:
        raw_residual = max(
            needed - replenished,
            0
        )

    residual_need = safe_int(
        raw_residual
    )

    risk_key = (
        alert.get("risk_key")
        or build_risk_key(
            branch=branch,
            product_code=product_code,
            size=size
        )
    )

    return {
        "risk_key": risk_key,
        "branch_id": str(branch_id) if branch_id is not None else None,
        "branch": branch,
        "product_code": product_code,
        "size": size,
        "priority": str(
            alert.get("priority", "MEDIUM")
        ),
        "risk_type": str(
            alert.get(
                "type",
                "Sin reposición"
            )
        ),
        "sold": safe_int(
            alert.get("sold")
        ),
        "stock": safe_int(
            alert.get("stock")
        ),
        "needed": needed,
        "replenished": replenished,
        "residual_need": residual_need,
        "average_velocity": safe_float(
            first_not_none(
                alert.get("average_velocity"),
                alert.get("velocity")
            )
        ),
        "coverage_days": safe_float(
            first_not_none(
                alert.get("coverage_days"),
                alert.get("risk_days")
            )
        ),
        "reason": alert.get("reason"),
        "status": alert.get("status"),
        "f8_modified": bool(
            alert.get("f8_modified")
        ),
        "automatic_replenished": safe_int(
            first_not_none(
                alert.get("automatic_replenished"),
                replenished
            )
        ),
        "product_status": alert.get(
            "product_status",
            "ACTIVE_PRODUCT"
        ),
        "gender": alert.get("gender"),
        "category": alert.get("category"),
        "alternative_action_type": alert.get(
            "alternative_action_type",
            "MANUAL_REVIEW"
        ),
        "alternative_origin": alert.get(
            "alternative_origin",
            ""
        ),
        "alternative_destination": alert.get(
            "alternative_destination",
            branch
        ),
        "alternative_quantity": safe_int(
            alert.get("alternative_quantity")
        ),
        "alternative_message": alert.get(
            "alternative_message",
            ""
        ),
        "alternative_confidence": alert.get(
            "alternative_confidence",
            "LOW"
        )
    }


def build_risk_history_point(
    snapshot,
    risk
):

    return {
        "execution_id": snapshot.execution_id,
        "created_at": snapshot.created_at,
        "risk_key": risk.get("risk_key"),
        "branch_id": risk.get("branch_id"),
        "branch": risk.get("branch", ""),
        "product_code": risk.get("product_code", ""),
        "size": risk.get("size", ""),
        "priority": risk.get("priority", "MEDIUM"),
        "risk_type": risk.get("risk_type", "Riesgo de quiebre"),
        "sold": safe_int(
            risk.get("sold")
        ),
        "stock": safe_int(
            risk.get("stock")
        ),
        "needed": safe_int(
            risk.get("needed")
        ),
        "residual_need": safe_int(
            risk.get("residual_need")
        ),
        "average_velocity": safe_float(
            risk.get("average_velocity")
        ),
        "coverage_days": safe_float(
            risk.get("coverage_days")
        ),
        "reason": risk.get("reason")
    }


def build_risk_comparison(
    current_point,
    previous_point
):

    current_priority = current_point.get(
        "priority"
    )

    previous_priority = (
        previous_point.get("priority")
        if previous_point is not None
        else None
    )

    current_residual = current_point.get(
        "residual_need"
    )

    previous_residual = (
        previous_point.get("residual_need")
        if previous_point is not None
        else None
    )

    trend = calculate_risk_trend(
        current_residual=current_residual,
        previous_residual=previous_residual,
        current_priority=current_priority,
        previous_priority=previous_priority
    )

    impact = calculate_risk_impact(
        trend
    )

    return {
        "risk_key": current_point.get("risk_key"),
        "branch_id": current_point.get("branch_id"),
        "branch": current_point.get("branch", ""),
        "product_code": current_point.get("product_code", ""),
        "size": current_point.get("size", ""),
        "current_execution_id": current_point.get("execution_id"),
        "previous_execution_id": (
            previous_point.get("execution_id")
            if previous_point is not None
            else None
        ),
        "current_priority": current_priority,
        "previous_priority": previous_priority,
        "current_needed": current_point.get("needed"),
        "previous_needed": (
            previous_point.get("needed")
            if previous_point is not None
            else None
        ),
        "current_stock": current_point.get("stock"),
        "previous_stock": (
            previous_point.get("stock")
            if previous_point is not None
            else None
        ),
        "current_residual_need": current_residual,
        "previous_residual_need": previous_residual,
        "trend": trend,
        "impact": impact
    }


def build_risk_key(
    branch,
    product_code,
    size
):

    return (
        f"{normalize_key_value(branch)}"
        f"__{normalize_key_value(product_code)}"
        f"__{normalize_key_value(size)}"
    )


def normalize_key_value(
    value
):

    return str(
        value
    ).strip().lower().replace(
        " ",
        "_"
    )


def extract_product_code_from_title(
    title
):

    if not title:
        return None

    parts = str(
        title
    ).split(
        "-"
    )

    if not parts:
        return None

    return parts[0].strip()


def extract_size_from_title(
    title
):

    if not title:
        return None

    match = re.search(
        r"Talle\s+([\w\.\-]+)",
        str(title),
        re.IGNORECASE
    )

    if match:
        return match.group(
            1
        ).strip()

    return None


def calculate_risk_trend(
    current_residual,
    previous_residual,
    current_priority,
    previous_priority
):

    if previous_residual is None and previous_priority is None:
        return "NEW"

    current_score = calculate_risk_score(
        residual_need=current_residual,
        priority=current_priority
    )

    previous_score = calculate_risk_score(
        residual_need=previous_residual,
        priority=previous_priority
    )

    if current_score > previous_score:
        return "WORSE"

    if current_score < previous_score:
        return "BETTER"

    return "STABLE"


def calculate_risk_score(
    residual_need,
    priority
):

    priority_weight = {
        "CRITICAL": 100,
        "HIGH": 70,
        "MEDIUM": 40,
        "LOW": 10
    }.get(
        str(priority).upper(),
        40
    )

    return priority_weight + safe_int(
        residual_need
    )


def calculate_risk_impact(
    trend
):

    if trend == "BETTER":
        return "POSITIVE"

    if trend == "WORSE":
        return "NEGATIVE"

    if trend == "NEW":
        return "ATTENTION"

    return "NEUTRAL"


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


def safe_float(
    value
):

    if value is None:
        return 0

    try:

        return round(
            float(
                value
            ),
            2
        )

    except (
        TypeError,
        ValueError
    ):

        return 0


def first_not_none(
    *values
):

    for value in values:

        if value is not None:
            return value

    return None
