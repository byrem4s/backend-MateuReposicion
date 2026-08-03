from app.models.replenishment_risk import (
    ReplenishmentRisk
)

from app.engine.risk.scoring_engine import (
    calculate_replenishment_ratio
)

from app.engine.demand.coverage_engine import (
    calculate_coverage_days
)


def calculate_replenishment_risk(
    units_sold: int,
    stock: int,
    needed: int,
    replenished: int
) -> ReplenishmentRisk:

    coverage_days = calculate_coverage_days(
        stock,
        units_sold
    )

    replenishment_ratio = calculate_replenishment_ratio(
        needed,
        replenished
    )

    residual_need = max(
        needed - replenished,
        0
    )

    velocity_score = calculate_velocity_score_v1(
        units_sold
    )

    coverage_score = calculate_coverage_score_v1(
        stock=stock,
        units_sold=units_sold,
        coverage_days=coverage_days
    )

    pre_risk_score = (
        velocity_score * 0.55
        +
        coverage_score * 0.45
    )

    post_risk_score = (
        pre_risk_score
        *
        (1 - replenishment_ratio)
    )

    final_priority = calculate_break_risk_priority(
        units_sold=units_sold,
        stock=stock,
        needed=needed,
        residual_need=residual_need,
        coverage_days=coverage_days
    )

    return ReplenishmentRisk(
        pre_risk_score=round(pre_risk_score, 2),
        post_risk_score=round(post_risk_score, 2),
        velocity_score=round(velocity_score, 2),
        coverage_score=round(coverage_score, 2),
        coverage_days=round(coverage_days, 2),
        replenishment_ratio=round(replenishment_ratio, 2),
        residual_need=residual_need,
        final_priority=final_priority
    )


def calculate_velocity_score_v1(
    units_sold
):

    if units_sold >= 12:
        return 100

    if units_sold >= 8:
        return 80

    if units_sold >= 4:
        return 55

    if units_sold >= 1:
        return 30

    return 0


def calculate_coverage_score_v1(
    stock,
    units_sold,
    coverage_days
):

    if units_sold <= 0:
        return 0

    if stock <= 0:
        return 100

    if coverage_days <= 2:
        return 100

    if coverage_days <= 4:
        return 80

    if coverage_days <= 6:
        return 55

    return 25


def calculate_break_risk_priority(
    units_sold,
    stock,
    needed,
    residual_need,
    coverage_days
):

    if residual_need <= 0:
        return "MEDIUM"

    if units_sold > 0 and stock <= 0:
        return "CRITICAL"

    if units_sold > 0 and coverage_days <= 2:
        return "CRITICAL"

    if needed >= 8 and coverage_days <= 4:
        return "CRITICAL"

    if units_sold > 0 and coverage_days <= 6:
        return "HIGH"

    if needed >= 5:
        return "HIGH"

    return "MEDIUM"