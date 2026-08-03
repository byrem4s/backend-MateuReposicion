# Evalúa si una sucursal puede donar stock de forma segura.
from app.engine.demand.coverage_engine import (
    calculate_coverage_days
)


MIN_DONOR_COVERAGE_DAYS = 7


def can_donate(
    stock: int,
    units_sold: int,
    quantity_to_transfer: int
) -> bool:

    remaining_stock = max(
        stock - quantity_to_transfer,
        0
    )

    coverage_days = calculate_coverage_days(
        remaining_stock,
        units_sold
    )

    return (
        coverage_days >=
        MIN_DONOR_COVERAGE_DAYS
    )


def calculate_donor_score(
    stock: int,
    units_sold: int
) -> float:

    coverage_days = calculate_coverage_days(
        stock,
        units_sold
    )

    if coverage_days >= 30:
        return 1.0

    if coverage_days >= 21:
        return 0.8

    if coverage_days >= 14:
        return 0.6

    if coverage_days >= 7:
        return 0.4

    return 0.1