from app.engine.risk.risk_engine import (
    calculate_replenishment_risk
)


def test_critical_risk():

    risk = calculate_replenishment_risk(

        units_sold=20,

        stock=1,

        needed=19,

        replenished=0
    )

    assert (
        risk.final_priority
        ==
        "CRITICAL"
    )


def test_low_risk():

    risk = calculate_replenishment_risk(

        units_sold=2,

        stock=20,

        needed=0,

        replenished=0
    )

    assert (
        risk.final_priority
        in
        [
            "LOW",
            "MEDIUM"
        ]
    )


test_critical_risk()

test_low_risk()

print(
    "Risk Engine Tests Passed"
)