# Calcula la necesidad de reposición antes de asignar stock.
from copy import copy

from app.models.replenishment_decision import (
    ReplenishmentDecision
)

from app.engine.risk.risk_engine import (
    calculate_replenishment_risk
)

from app.core.product_rules import (
    PRODUCT_STATUS_ACTIVE,
    apply_product_status,
    calculate_total_sales_by_product_variant,
    calculate_total_stock_by_product_variant,
    copy_product_metadata,
    make_branch_product_variant_key,
    make_product_variant_key
)

from app.core.branch_rules import (
    enrich_item_with_branch_profile,
    get_branch_demand_weight,
    get_branch_working_days
)


def calculate_replenishment_needs(
    stock_items,
    sales_items,
    deposito_items=None
):

    if deposito_items is None:
        deposito_items = []

    grouped_sales = aggregate_sales_items(
        sales_items
    )

    company_stock_by_variant = calculate_total_stock_by_product_variant(
        stock_items=stock_items,
        deposito_items=deposito_items
    )

    company_sales_by_variant = calculate_total_sales_by_product_variant(
        sales_items=grouped_sales
    )

    stock_map = {}

    for item in stock_items:

        key = make_branch_product_variant_key(
            item
        )

        stock_map[key] = stock_map.get(
            key,
            0
        ) + int(
            getattr(
                item,
                "stock",
                0
            ) or 0
        )

    decisions = []

    for sale in grouped_sales:

        key = make_branch_product_variant_key(
            sale
        )

        current_stock = stock_map.get(
            key,
            0
        )

        working_days = get_branch_working_days(
            sale.branch
        )

        demand_weight = get_branch_demand_weight(
            sale.branch
        )

        adjusted_units_sold = round(
            sale.units_sold * demand_weight
        )

        daily_sales_rate = 0

        if working_days > 0:

            daily_sales_rate = round(
                sale.units_sold / working_days,
                2
            )

        needed = max(
            adjusted_units_sold - current_stock,
            0
        )

        if needed <= 0:
            continue

        replenished = 0

        risk = calculate_replenishment_risk(
            units_sold=adjusted_units_sold,
            stock=current_stock,
            needed=needed,
            replenished=replenished
        )

        decision = ReplenishmentDecision(
            branch=sale.branch,
            product_code=sale.barcode,
            size=sale.size,
            current_stock=current_stock,
            units_sold=adjusted_units_sold,
            needed=needed,
            replenished=replenished,
            residual_need=risk.residual_need,
            risk=risk
        )

        decision = copy_product_metadata(
            decision,
            sale
        )

        decision = enrich_item_with_branch_profile(
            decision
        )

        variant_key = make_product_variant_key(
            sale
        )

        decision = apply_product_status(
            item=decision,
            total_stock=company_stock_by_variant.get(
                variant_key,
                0
            ),
            total_sales=company_sales_by_variant.get(
                variant_key,
                0
            )
        )

        # Una necesidad de reposición activa siempre tiene prioridad sobre
        # cualquier análisis comercial de outlet. Las recomendaciones de
        # outlet deben vivir en otro flujo y nunca reemplazar una reposición.
        decision.product_status = PRODUCT_STATUS_ACTIVE

        try:
            decision.daily_sales_rate = daily_sales_rate
            decision.adjusted_units_sold = adjusted_units_sold
            decision.working_days = working_days
            decision.demand_weight = demand_weight

        except Exception:
            pass

        decisions.append(
            decision
        )

    return decisions


def aggregate_sales_items(
    sales_items
):
    """Consolida ventas repetidas por sucursal, producto y talle.

    Sin esta consolidación, dos filas del mismo producto podían crear dos
    necesidades independientes usando el mismo stock inicial, inflando el
    pedido y generando filas duplicadas en el F8.
    """

    grouped = {}
    order = []

    for sale in sales_items or []:

        key = make_branch_product_variant_key(
            sale
        )

        if key not in grouped:

            representative = copy(
                sale
            )

            representative.units_sold = 0
            representative.daily_sales = []

            grouped[key] = representative
            order.append(key)

        target = grouped[key]

        target.units_sold += safe_int(
            getattr(
                sale,
                "units_sold",
                0
            )
        )

        target.daily_sales = sum_daily_sales(
            target.daily_sales,
            getattr(
                sale,
                "daily_sales",
                []
            )
        )

    return [
        grouped[key]
        for key in order
    ]


def sum_daily_sales(
    left,
    right
):

    left = list(
        left or []
    )

    right = list(
        right or []
    )

    length = max(
        len(left),
        len(right)
    )

    result = []

    for index in range(length):

        left_value = safe_int(
            left[index]
            if index < len(left)
            else 0
        )

        right_value = safe_int(
            right[index]
            if index < len(right)
            else 0
        )

        result.append(
            left_value + right_value
        )

    return result


def safe_int(
    value
):

    try:
        return int(
            float(
                value or 0
            )
        )

    except (
        TypeError,
        ValueError
    ):
        return 0
