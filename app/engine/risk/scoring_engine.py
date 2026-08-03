# Calcula scores numéricos de riesgo operacional.
def calculate_velocity_score(
    units_sold: int
) -> float:

    if units_sold >= 20:
        return 1.0

    if units_sold >= 10:
        return 0.7

    if units_sold >= 5:
        return 0.4

    return 0.1


def calculate_coverage_score(
    stock: int,
    units_sold: int
) -> float:

    if units_sold <= 0:
        return 0.0

    coverage_days = stock / units_sold

    if coverage_days <= 1:
        return 1.0

    if coverage_days <= 3:
        return 0.7

    if coverage_days <= 7:
        return 0.4

    return 0.1


def calculate_replenishment_ratio(
    needed: int,
    replenished: int
) -> float:

    if needed <= 0:
        return 1.0

    return replenished / needed