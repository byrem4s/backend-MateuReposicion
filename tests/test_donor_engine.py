from app.engine.supply.donor_engine import (
    can_donate
)


def test_valid_donor():

    result = can_donate(

        stock=20,

        units_sold=2,

        quantity_to_transfer=5
    )

    assert result is True


def test_invalid_donor():

    result = can_donate(

        stock=5,

        units_sold=10,

        quantity_to_transfer=4
    )

    assert result is False


test_valid_donor()

test_invalid_donor()

print(
    "Donor Engine Tests Passed"
)