# prueba pipeline completo.
from app.models.stock_model import (
    StockItem
)

from app.models.sales_model import (
    SalesItem
)

from app.engine.demand_engine import (
    calculate_replenishment_needs
)

from app.engine.supply.allocation_engine import (
    build_transfer_plan
)

from app.engine.supply.resolution_engine import (
    apply_transfers_to_decisions
)


stock_items = [

    StockItem(
        branch="Sucursal A",
        category="Running",
        barcode="ABC123",
        size="42",
        stock=20
    ),

    StockItem(
        branch="Sucursal B",
        category="Running",
        barcode="ABC123",
        size="42",
        stock=2
    )
]


sales_items = [

    SalesItem(
        branch="Sucursal B",
        category="Running",
        barcode="ABC123",
        size="42",
        units_sold=10,
        daily_sales=[1,1,2,1,2,1,2]
    )
]


decisions = calculate_replenishment_needs(
    stock_items,
    sales_items
)

transfers = build_transfer_plan(
    decisions,
    stock_items
)

resolved = apply_transfers_to_decisions(
    decisions,
    transfers
)

assert len(transfers) > 0

assert (
    resolved[0].replenished
    >
    0
)

print(
    "Allocation Engine Tests Passed"
)