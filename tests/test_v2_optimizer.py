from itertools import permutations

from app.engine.v2_optimizer import (
    AllocationRules,
    DemandNeed,
    RecentTransfer,
    SupplyPosition,
    optimize_replenishment,
)


RULES = AllocationRules()


def need(branch: str, quantity: int = 4) -> DemandNeed:
    return DemandNeed(
        branch=branch,
        sku="SKU-1",
        size="42",
        current_stock=0,
        target_stock=quantity,
        daily_demand_rate=1,
        priority_score=100,
    )


def test_depot_is_used_first_and_can_reach_zero():
    result = optimize_replenishment(
        needs=[need("A", 4)],
        supplies=[
            SupplyPosition(
                branch="SUCURSAL_DONANTE",
                sku="SKU-1",
                size="42",
                physical_stock=10,
                daily_demand_rate=0,
            ),
            SupplyPosition(
                branch="DEPOSITO",
                sku="SKU-1",
                size="42",
                physical_stock=4,
                is_depot=True,
            ),
        ],
        rules=RULES,
    )
    assert len(result.recommendations) == 1
    recommendation = result.recommendations[0]
    assert recommendation.origin == "DEPOSITO"
    assert recommendation.quantity == 4
    assert recommendation.source_stock_after == 0
    assert recommendation.fulfillment_status == "COMPLETE"


def test_branch_reserve_depends_on_demand():
    result = optimize_replenishment(
        needs=[
            DemandNeed(
                branch="DESTINO",
                sku="LOW",
                size="U",
                current_stock=0,
                target_stock=10,
                daily_demand_rate=1,
                priority_score=1,
            ),
            DemandNeed(
                branch="DESTINO",
                sku="HIGH",
                size="U",
                current_stock=0,
                target_stock=10,
                daily_demand_rate=1,
                priority_score=1,
            ),
        ],
        supplies=[
            SupplyPosition(
                branch="DONANTE",
                sku="LOW",
                size="U",
                physical_stock=5,
                daily_demand_rate=0.2,
            ),
            SupplyPosition(
                branch="DONANTE",
                sku="HIGH",
                size="U",
                physical_stock=5,
                daily_demand_rate=0.8,
            ),
        ],
        rules=RULES,
    )
    quantities = {
        item.sku: item.quantity
        for item in result.recommendations
    }
    reserves = {
        item.sku: item.donor_reserve
        for item in result.recommendations
    }
    assert quantities == {"HIGH": 3, "LOW": 4}
    assert reserves == {"HIGH": 2, "LOW": 1}


def test_scarcity_is_fair_and_deterministic_for_any_input_order():
    inputs = [need("A"), need("B"), need("C")]
    outputs = set()
    for permutation in permutations(inputs):
        result = optimize_replenishment(
            needs=list(permutation),
            supplies=[
                SupplyPosition(
                    branch="DEPOSITO",
                    sku="SKU-1",
                    size="42",
                    physical_stock=5,
                    is_depot=True,
                )
            ],
            rules=RULES,
        )
        outputs.add(
            tuple(
                (
                    item.destination,
                    item.quantity,
                )
                for item in result.recommendations
            )
        )
    assert len(outputs) == 1
    assert outputs.pop() == (("A", 2), ("B", 2), ("C", 1))


def test_priority_objective_completes_highest_need_before_splitting():
    result = optimize_replenishment(
        needs=[need("A", 4), need("B", 4), need("C", 4)],
        supplies=[
            SupplyPosition(
                branch="DEPOSITO",
                sku="SKU-1",
                size="42",
                physical_stock=5,
                is_depot=True,
            )
        ],
        rules=AllocationRules(allocation_objective="PRIORITY"),
    )
    assert [
        (item.destination, item.quantity)
        for item in result.recommendations
    ] == [("A", 4), ("B", 1)]


def test_branch_is_used_only_after_depot_is_exhausted():
    result = optimize_replenishment(
        needs=[need("A", 5)],
        supplies=[
            SupplyPosition(
                branch="DONANTE",
                sku="SKU-1",
                size="42",
                physical_stock=5,
                daily_demand_rate=0,
            ),
            SupplyPosition(
                branch="DEPOSITO",
                sku="SKU-1",
                size="42",
                physical_stock=2,
                is_depot=True,
            ),
        ],
        rules=RULES,
    )
    assert [
        (item.origin, item.quantity)
        for item in result.recommendations
    ] == [("DEPOSITO", 2), ("DONANTE", 3)]
    assert all(
        item.fulfillment_status == "COMPLETE"
        for item in result.recommendations
    )


def test_reverse_transfer_is_blocked_by_distance_window():
    supply = SupplyPosition(
        branch="B",
        sku="SKU-1",
        size="42",
        physical_stock=5,
        daily_demand_rate=0,
    )
    blocked = optimize_replenishment(
        needs=[need("A", 3)],
        supplies=[supply],
        recent_transfers=[
            RecentTransfer(
                origin="A",
                destination="B",
                sku="SKU-1",
                size="42",
                age_days=2,
                block_days=3,
            )
        ],
        rules=RULES,
    )
    allowed = optimize_replenishment(
        needs=[need("A", 3)],
        supplies=[supply],
        recent_transfers=[
            RecentTransfer(
                origin="A",
                destination="B",
                sku="SKU-1",
                size="42",
                age_days=3,
                block_days=3,
            )
        ],
        rules=RULES,
    )
    assert blocked.recommendations == ()
    assert len(allowed.recommendations) == 1
