from app.services.alert_action_service import (
    get_alert_recommendation
)

from app.services.analytics_service import (
    get_alert_case_data
)

from app.services.product_risk_history_service import (
    get_latest_product_risk_comparison,
    get_product_risk_history_by_key,
    normalize_alert_risk
)

from app.db.repositories.analysis_snapshot_repository import (
    get_analysis_snapshot_by_execution_id,
    get_latest_analysis_snapshot
)

def get_risk_detail(
    risk_key,
    execution_id=None
):

    if execution_id is not None:

        snapshot = get_analysis_snapshot_by_execution_id(
            execution_id=execution_id
        )

        if snapshot is None:
            return None

        current_case = get_alert_case_data(
            risk_key=risk_key,
            execution_id=execution_id
        )

    else:

        snapshot = get_latest_analysis_snapshot()

        if snapshot is None:
            return None

        current_case = get_alert_case_data(
            risk_key=risk_key
        )

    current_risk = (
        normalize_alert_risk(
            current_case
        )
        if current_case is not None
        else None
    )

    if current_risk is None:
        return None

    history = get_product_risk_history_by_key(
        risk_key=risk_key,
        limit=10
    )

    comparison = get_latest_product_risk_comparison(
        risk_key=risk_key
    )

    recommendation = None

    if execution_id is None:

        recommendation = get_alert_recommendation(
            risk_key=risk_key
        )

    return {
        "current": build_current_detail(
            current_risk
        ),
        "history": build_history(
            history
        ),
        "comparison": build_comparison(
            comparison
        ),
        "recommendation": build_recommendation(
            recommendation
        )
    }


def build_current_detail(
    risk
):

    return {
        "risk_key": risk.get("risk_key"),
        "branch_id": risk.get("branch_id"),
        "branch": risk.get("branch", ""),
        "product_code": risk.get("product_code", ""),
        "size": str(
            risk.get("size", "")
        ),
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


def build_history(
    history
):

    return [
        {
            "execution_id": item.get("execution_id"),
            "created_at": item.get("created_at"),
            "priority": item.get("priority", "MEDIUM"),
            "sold": safe_int(
                item.get("sold")
            ),
            "stock": safe_int(
                item.get("stock")
            ),
            "needed": safe_int(
                item.get("needed")
            ),
            "residual_need": safe_int(
                item.get("residual_need")
            ),
            "average_velocity": safe_float(
                item.get("average_velocity")
            ),
            "coverage_days": safe_float(
                item.get("coverage_days")
            )
        }
        for item in history
    ]


def build_comparison(
    comparison
):

    if comparison is None:
        return None

    return {
        "current_execution_id": comparison.get("current_execution_id"),
        "previous_execution_id": comparison.get("previous_execution_id"),
        "current_priority": comparison.get("current_priority"),
        "previous_priority": comparison.get("previous_priority"),
        "current_needed": comparison.get("current_needed"),
        "previous_needed": comparison.get("previous_needed"),
        "current_stock": comparison.get("current_stock"),
        "previous_stock": comparison.get("previous_stock"),
        "current_residual_need": comparison.get("current_residual_need"),
        "previous_residual_need": comparison.get("previous_residual_need"),
        "trend": comparison.get("trend", "NO_DATA"),
        "impact": comparison.get("impact", "NO_DATA")
    }


def build_recommendation(
    recommendation
):

    if recommendation is None:
        return None

    return {
        "title": recommendation.get("title", ""),
        "reason": recommendation.get("reason", ""),
        "confidence": recommendation.get("confidence", "MEDIUM"),
        "suggested_origin": recommendation.get("suggested_origin", ""),
        "suggested_destination": recommendation.get("suggested_destination", ""),
        "suggested_quantity": safe_int(
            recommendation.get("suggested_quantity")
        ),
        "can_add_to_f8": bool(
            recommendation.get("can_add_to_f8")
        ),
        "already_added": bool(
            recommendation.get("already_added")
        ),
        "action_message": recommendation.get(
            "action_message",
            ""
        ),
        "draft_id": recommendation.get("draft_id")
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


def safe_float(
    value
):

    if value is None:
        return None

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
        return None