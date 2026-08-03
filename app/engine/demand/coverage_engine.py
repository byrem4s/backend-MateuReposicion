# Calcula días estimados de cobertura operacional.
def calculate_daily_velocity(
    units_sold: int,
    period_days: int = 7
) -> float:

    if period_days <= 0:
        return 0.0

    return units_sold / period_days


def calculate_coverage_days(
    stock: int,
    units_sold: int,
    period_days: int = 7
) -> float:

    daily_velocity = calculate_daily_velocity(
        units_sold,
        period_days
    )

    if daily_velocity <= 0:
        return 999.0

    return stock / daily_velocity