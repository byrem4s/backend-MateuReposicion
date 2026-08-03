import os
from copy import deepcopy

os.environ.setdefault(
    "DATABASE_URL",
    "sqlite+pysqlite:////tmp/retail_alert_action_tests.db",
)

from app.core.paths import CURRENT_BATCH_SALES_DIR, DEPOSITO_FILE, STOCK_FILE
from app.db.database import engine
from app.db.models.f8_draft_model import F8Draft, F8DraftRow
from app.db.repositories.f8_draft_repository import create_f8_draft
from app.engine.demand_engine import calculate_replenishment_needs
from app.engine.excel_loader import (
    load_deposito_file,
    load_sales_files,
    load_stock_file,
)
from app.engine.supply_engine import (
    build_transfer_suggestions,
    normalize_transfer_suggestions,
)
from app.output.transfer_builder import build_transfer_rows
from app.services.f8_validation_service import (
    get_f8_draft_validation,
    validate_f8_draft_or_raise,
)


def reset_f8_tables():
    F8DraftRow.__table__.drop(engine, checkfirst=True)
    F8Draft.__table__.drop(engine, checkfirst=True)
    F8Draft.__table__.create(engine)
    F8DraftRow.__table__.create(engine)


def test_generated_f8_is_ready_to_confirm():
    reset_f8_tables()

    stock = load_stock_file(str(STOCK_FILE))
    sales = load_sales_files(str(CURRENT_BATCH_SALES_DIR))
    deposito = load_deposito_file(str(DEPOSITO_FILE))

    decisions = calculate_replenishment_needs(
        stock_items=stock,
        sales_items=sales,
        deposito_items=deposito,
    )
    transfers = build_transfer_suggestions(
        decisions=decisions,
        stock_items=deepcopy(stock),
        deposito_items=deepcopy(deposito),
    )
    transfers = normalize_transfer_suggestions(
        transfers=transfers,
        stock_items=stock,
        deposito_items=deposito,
    )
    rows = build_transfer_rows(transfers)

    draft = create_f8_draft(
        execution_id=9001,
        rows=rows,
    )
    validation = get_f8_draft_validation(draft.id)

    assert rows
    assert validation["can_confirm"] is True
    assert all(row["is_valid"] for row in validation["rows"])


def test_empty_f8_cannot_be_confirmed():
    reset_f8_tables()

    draft = create_f8_draft(
        execution_id=9002,
        rows=[],
    )
    validation = get_f8_draft_validation(draft.id)

    assert validation["can_confirm"] is False

    try:
        validate_f8_draft_or_raise(draft.id)
    except ValueError as error:
        assert str(error) == "El F8 no contiene filas para confirmar."
    else:
        raise AssertionError("Un F8 vacío no debe poder confirmarse")
