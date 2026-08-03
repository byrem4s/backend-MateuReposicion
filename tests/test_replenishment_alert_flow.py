from types import SimpleNamespace

from app.engine.aggregation_engine import (
    build_alerts,
    rebuild_alert_cases_from_f8,
)
from app.engine.demand_engine import calculate_replenishment_needs
from app.engine.supply_engine import normalize_transfer_suggestions
from app.models.sales_model import SalesItem
from app.models.stock_model import StockItem
from app.models.transfer_model import TransferSuggestion


def make_decision(
    *,
    branch="Calle 12",
    product_code="SKU-1",
    size="42",
    needed=5,
    sold=5,
    stock=0,
    priority="HIGH",
):
    return SimpleNamespace(
        branch=branch,
        product_code=product_code,
        size=size,
        current_stock=stock,
        units_sold=sold,
        needed=needed,
        replenished=0,
        residual_need=needed,
        working_days=6,
        gender="VARIOS",
        category="02-CALZADO",
        risk=SimpleNamespace(
            final_priority=priority,
            coverage_days=0,
            residual_need=needed,
        ),
    )


def make_transfer(quantity, origin="Depósito Central", destination="Calle 12"):
    return TransferSuggestion(
        origin=origin,
        destination=destination,
        barcode="SKU-1",
        size="42",
        quantity=quantity,
        priority="HIGH",
        reason="Prueba",
    )


def test_completed_replenishment_is_not_an_alert():
    response = build_alerts(
        decisions=[make_decision(needed=5)],
        transfers=[make_transfer(5)],
        stock_items=[],
        deposito_items=[],
    )

    assert response["summary"]["total"] == 0
    assert response["alerts"] == []
    assert response["cases"][0]["replenished"] == 5
    assert response["cases"][0]["residual_need"] == 0


def test_partial_alert_reports_needed_replenished_and_pending():
    response = build_alerts(
        decisions=[make_decision(needed=5)],
        transfers=[make_transfer(2)],
        stock_items=[],
        deposito_items=[],
    )

    alert = response["alerts"][0]

    assert alert["needed"] == 5
    assert alert["replenished"] == 2
    assert alert["residual_need"] == 3
    assert alert["type"] == "Reposición parcial"
    assert "agregó 2 al F8" in alert["reason"]
    assert "quedan 3" in alert["reason"]


def test_only_protected_stock_is_offered_as_exception():
    protected_source = StockItem(
        branch="Calle 47",
        category="02-CALZADO",
        barcode="SKU-1",
        size="42",
        stock=1,
    )

    response = build_alerts(
        decisions=[make_decision(needed=5)],
        transfers=[],
        stock_items=[protected_source],
        deposito_items=[],
    )

    alert = response["alerts"][0]

    assert alert["alternative_action_type"] == "USE_PROTECTED_STOCK"
    assert alert["alternative_origin"] == "Calle 47"
    assert alert["alternative_quantity"] == 1
    assert "Acción excepcional" in alert["alternative_message"]


def test_normal_transferable_stock_is_not_presented_as_post_analysis_action():
    source_that_engine_should_have_used = StockItem(
        branch="Calle 47",
        category="02-CALZADO",
        barcode="SKU-1",
        size="42",
        stock=3,
    )

    response = build_alerts(
        decisions=[make_decision(needed=5)],
        transfers=[],
        stock_items=[source_that_engine_should_have_used],
        deposito_items=[],
    )

    alert = response["alerts"][0]

    assert alert["alternative_action_type"] == "MANUAL_REVIEW"
    assert alert["alternative_origin"] == ""
    assert alert["alternative_quantity"] == 0


def test_alerts_follow_the_current_edited_f8():
    automatic = build_alerts(
        decisions=[make_decision(needed=5)],
        transfers=[make_transfer(2)],
        stock_items=[],
        deposito_items=[],
    )["cases"]

    completed_cases = rebuild_alert_cases_from_f8(
        cases=automatic,
        f8_rows=[
            {
                "DESTINO": "Calle 12",
                "CODIGO": "SKU-1",
                "TALLE": "42",
                "CANTIDAD": 5,
            }
        ],
    )

    assert completed_cases[0]["replenished"] == 5
    assert completed_cases[0]["residual_need"] == 0
    assert completed_cases[0]["status"] == "COMPLETED"
    assert completed_cases[0]["f8_modified"] is True

    reduced_cases = rebuild_alert_cases_from_f8(
        cases=automatic,
        f8_rows=[
            {
                "destination": "Calle 12",
                "code": "SKU-1",
                "size": "42",
                "quantity": 1,
            }
        ],
    )

    assert reduced_cases[0]["replenished"] == 1
    assert reduced_cases[0]["residual_need"] == 4
    assert "El F8 fue editado" in reduced_cases[0]["reason"]


def test_duplicate_sales_rows_create_one_need():
    stock = [
        StockItem(
            branch="Sucursal A",
            category="02-CALZADO",
            barcode="SKU-2",
            size="40",
            stock=0,
        )
    ]

    sales = [
        SalesItem(
            branch="Sucursal A",
            category="02-CALZADO",
            barcode="SKU-2",
            size="40",
            units_sold=2,
            daily_sales=[1, 1],
        ),
        SalesItem(
            branch="Sucursal A",
            category="02-CALZADO",
            barcode="SKU-2",
            size="40",
            units_sold=3,
            daily_sales=[1, 2],
        ),
    ]

    decisions = calculate_replenishment_needs(
        stock_items=stock,
        sales_items=sales,
        deposito_items=[],
    )

    assert len(decisions) == 1
    assert decisions[0].units_sold == 5
    assert decisions[0].needed == 5


def test_transfer_normalization_groups_and_caps_physical_stock():
    stock = [
        StockItem(
            branch="Calle 47",
            category="02-CALZADO",
            barcode="SKU-1",
            size="42",
            stock=5,
        )
    ]

    transfers = [
        make_transfer(4, origin="Calle 47"),
        make_transfer(4, origin="Calle 47"),
    ]

    normalized = normalize_transfer_suggestions(
        transfers=transfers,
        stock_items=stock,
        deposito_items=[],
    )

    assert len(normalized) == 1
    assert normalized[0].quantity == 5
