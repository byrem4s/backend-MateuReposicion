# construira transferencias inteligentes reales.
# Asigna donantes inteligentes a sucursales en riesgo.
from app.models.transfer_suggestion import (
    TransferSuggestion
)

from app.engine.supply.donor_engine import (
    can_donate,
    calculate_donor_score
)

from app.engine.demand.coverage_engine import (
    calculate_coverage_days
)


def build_transfer_plan(
    decisions,
    stock_items
):

    transfers = []

    sorted_decisions = sorted(

        decisions,

        key=lambda d: d.risk.post_risk_score,

        reverse=True
    )

    for decision in sorted_decisions:

        needed = decision.residual_need

        if needed <= 0:
            continue

        for stock_item in stock_items:

            if stock_item.branch == decision.branch:
                continue

            if stock_item.barcode != decision.product_code:
                continue

            if stock_item.size != decision.size:
                continue

            available_quantity = min(
                stock_item.stock,
                needed
            )

            if available_quantity <= 0:
                continue

            donor_sales = 1

            if not can_donate(

                stock=stock_item.stock,

                units_sold=donor_sales,

                quantity_to_transfer=available_quantity
            ):
                continue

            donor_coverage = calculate_coverage_days(

                stock_item.stock - available_quantity,

                donor_sales
            )

            transfer = TransferSuggestion(

                donor_branch=stock_item.branch,

                receiver_branch=decision.branch,

                product_code=decision.product_code,

                size=decision.size,

                quantity=available_quantity,

                donor_coverage_days=round(
                    donor_coverage,
                    2
                ),

                receiver_priority=(
                    decision.risk.final_priority
                )
            )

            transfers.append(
                transfer
            )

            needed -= available_quantity

            stock_item.stock -= available_quantity

            if needed <= 0:
                break

    return transfers