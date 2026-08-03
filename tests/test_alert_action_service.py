import os
from types import SimpleNamespace

os.environ.setdefault(
    "DATABASE_URL",
    "sqlite+pysqlite:////tmp/retail_alert_action_tests.db",
)

from app.services import alert_action_service as service


def test_existing_automatic_row_is_incremented_for_protected_stock(monkeypatch):
    recommendation = {
        "risk_key": "risk-1",
        "priority": "HIGH",
        "action_type": "USE_PROTECTED_STOCK",
        "title": "Usar stock protegido",
        "reason": "Necesitaba 5, repuesto 4, pendiente 1.",
        "confidence": "MEDIUM",
        "branch": "Calle 12",
        "product_code": "SKU-1",
        "size": "42",
        "sold": 5,
        "stock": 0,
        "needed": 5,
        "residual_need": 1,
        "suggested_origin": "Calle 47",
        "suggested_destination": "Calle 12",
        "suggested_quantity": 1,
        "can_add_to_f8": True,
        "already_added": False,
        "action_message": "Usar una unidad protegida.",
        "draft_id": 10,
    }

    monkeypatch.setattr(
        service,
        "get_alert_recommendation",
        lambda risk_key: dict(recommendation),
    )
    monkeypatch.setattr(
        service,
        "get_draft_by_id",
        lambda draft_id: {"id": draft_id, "status": "DRAFT"},
    )

    existing_row = SimpleNamespace(id=99, quantity=4)

    monkeypatch.setattr(
        service,
        "find_duplicate_row",
        lambda **kwargs: existing_row,
    )

    captured = {}

    def fake_update_row_in_draft(draft_id, row_id, data):
        captured.update(
            draft_id=draft_id,
            row_id=row_id,
            quantity=data["quantity"],
        )
        return {
            "id": draft_id,
            "execution_id": 1,
            "status": "DRAFT",
            "rows": [],
        }

    monkeypatch.setattr(
        service,
        "update_row_in_draft",
        fake_update_row_in_draft,
    )
    monkeypatch.setattr(
        service,
        "add_row_to_draft",
        lambda **kwargs: (_ for _ in ()).throw(
            AssertionError("No debe crear una fila duplicada")
        ),
    )
    monkeypatch.setattr(
        service,
        "notify_recommendation_added_to_f8",
        lambda **kwargs: None,
    )

    result = service.add_alert_recommendation_to_f8(
        risk_key="risk-1",
        payload={"quantity": 1},
    )

    assert captured == {
        "draft_id": 10,
        "row_id": 99,
        "quantity": 5,
    }
    assert result["recommendation"]["residual_need"] == 0
    assert result["recommendation"]["already_added"] is True
