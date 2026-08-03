# Valida cálculo de cobertura.
from app.engine.demand.coverage_engine import (
    calculate_coverage_days
)


def test_low_coverage():

    result = calculate_coverage_days(

        stock=2,

        units_sold=14
    )

    assert result <= 1


def test_high_coverage():

    result = calculate_coverage_days(

        stock=20,

        units_sold=2
    )

    assert result >= 30


test_low_coverage()

test_high_coverage()

print(
    "Coverage Engine Tests Passed"
)