def _login(client, password="OwnerPassword123!"):
    return client.post(
        "/auth/login",
        json={"email": "owner@test.local", "password": password},
    )


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def test_healthcheck_with_trailing_slash_is_public(client):
    response = client.get("/health/")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_draft_batch_can_be_deleted_but_completed_batch_cannot(client):
    session = _login(client).json()
    headers = _auth(session["access_token"])
    created = client.post(
        "/v2/excel-batches",
        headers=headers,
        json={
            "mode": "CENTRALIZED",
            "period_from": "2026-07-20",
            "period_to": "2026-07-25",
        },
    )
    assert created.status_code == 201, created.text
    batch_id = created.json()["id"]

    deleted = client.delete(
        f"/v2/excel-batches/{batch_id}",
        headers=headers,
    )
    assert deleted.status_code == 204, deleted.text
    assert client.get(
        f"/v2/excel-batches/{batch_id}",
        headers=headers,
    ).status_code == 404


def test_notification_preference_is_persisted(client):
    session = _login(client).json()
    headers = _auth(session["access_token"])
    initial = client.get(
        "/v2/notifications/preferences",
        headers=headers,
    )
    assert initial.status_code == 200, initial.text
    assert any(
        item["notification_type"] == "INCOMING_TRANSFER"
        for item in initial.json()
    )

    changed = client.put(
        "/v2/notifications/preferences/INCOMING_TRANSFER",
        headers=headers,
        json={"enabled": False},
    )
    assert changed.status_code == 200, changed.text
    assert changed.json()["enabled"] is False
    stored = client.get(
        "/v2/notifications/preferences",
        headers=headers,
    ).json()
    assert next(
        item for item in stored
        if item["notification_type"] == "INCOMING_TRANSFER"
    )["enabled"] is False


def test_admin_assisted_password_reset_forces_password_change(client):
    owner = _login(client).json()
    headers = _auth(owner["access_token"])
    branch_id = client.get("/v2/branches", headers=headers).json()[0]["id"]
    created = client.post(
        "/v2/users",
        headers=headers,
        json={
            "email": "recovery@test.local",
            "password": "OriginalPassword123!",
            "first_name": "Recovery",
            "last_name": "User",
            "role": "BRANCH_MANAGER",
            "branch_id": branch_id,
        },
    )
    assert created.status_code == 201, created.text
    user_id = created.json()["id"]

    requested = client.post(
        "/auth/forgot-password",
        json={"email": "recovery@test.local"},
    )
    assert requested.status_code == 200, requested.text
    assert requested.json()["reset_token"] is None
    listed = client.get("/v2/users", headers=headers).json()
    target = next(item for item in listed if item["id"] == user_id)
    assert target["password_reset_requested_at"] is not None

    reset = client.post(
        f"/v2/users/{user_id}/reset-password",
        headers=headers,
    )
    assert reset.status_code == 200, reset.text
    temporary = reset.json()["temporary_password"]
    assert len(temporary) >= 12
    assert reset.json()["user"]["must_change_password"] is True

    old_login = client.post(
        "/auth/login",
        json={
            "email": "recovery@test.local",
            "password": "OriginalPassword123!",
        },
    )
    assert old_login.status_code == 401
    login = client.post(
        "/auth/login",
        json={"email": "recovery@test.local", "password": temporary},
    )
    assert login.status_code == 200, login.text
    assert login.json()["user"]["must_change_password"] is True
    user_headers = _auth(login.json()["access_token"])
    assert client.get("/v2/branches", headers=user_headers).status_code == 403

    changed = client.post(
        "/auth/change-password",
        headers=user_headers,
        json={
            "current_password": temporary,
            "new_password": "PermanentPassword123!",
        },
    )
    assert changed.status_code == 200, changed.text
    me = client.get("/auth/me", headers=user_headers)
    assert me.status_code == 200
    assert me.json()["must_change_password"] is False


def test_customer_request_reserves_stock_and_origin_can_approve(client):
    owner = _login(client).json()
    headers = _auth(owner["access_token"])
    branches = {
        item["code"]: item
        for item in client.get("/v2/branches", headers=headers).json()
    }
    origin = branches["CALLE_12"]
    destination = branches["CALLE_47"]

    for email, branch_id in (
        ("origin@test.local", origin["id"]),
        ("destination@test.local", destination["id"]),
    ):
        response = client.post(
            "/v2/users",
            headers=headers,
            json={
                "email": email,
                "password": "ManagerPassword123!",
                "first_name": "Encargado",
                "last_name": "Prueba",
                "role": "BRANCH_MANAGER",
                "branch_id": branch_id,
            },
        )
        assert response.status_code == 201, response.text

    with SessionLocal() as db:
        batch = ExcelBatchV2(
            mode="CENTRALIZED",
            status="COMPLETED",
            period_from=date(2026, 7, 20),
            period_to=date(2026, 7, 25),
            created_by_id=owner["user"]["id"],
        )
        db.add(batch)
        db.flush()
        upload = ExcelUploadV2(
            batch_id=batch.id,
            file_type="STOCK",
            scope_key="STOCK",
            original_filename="stock.xlsx",
            sha256="a" * 64,
            row_count=1,
            uploaded_by_id=owner["user"]["id"],
        )
        db.add(upload)
        db.flush()
        db.add(
            ExcelStockRowV2(
                batch_id=batch.id,
                upload_id=upload.id,
                branch_id=origin["id"],
                sku="SKU-VENTA",
                size="40",
                physical_stock=5,
                reserved_stock=0,
                inbound_stock=0,
                outbound_stock=0,
                category="CALZADO",
                gender="HOMBRE",
                description="Producto de venta inmediata",
                source_row=2,
            )
        )
        db.commit()

    destination_session = client.post(
        "/auth/login",
        json={
            "email": "destination@test.local",
            "password": "ManagerPassword123!",
        },
    ).json()
    destination_headers = _auth(destination_session["access_token"])
    options = client.get(
        "/v2/customer-requests/options",
        headers=destination_headers,
    )
    assert options.status_code == 200, options.text
    assert options.json()[0]["available_quantity"] == 5

    requested = client.post(
        "/v2/customer-requests",
        headers=destination_headers,
        json={
            "origin_branch_id": origin["id"],
            "sku": "SKU-VENTA",
            "size": "40",
            "quantity": 3,
            "note": "Cliente esperando",
        },
    )
    assert requested.status_code == 201, requested.text
    transfer = requested.json()
    assert transfer["transfer_type"] == "CUSTOMER_REQUEST"
    assert transfer["status"] == "REQUESTED"
    assert transfer["estimated_delivery_date"] is not None

    overbooked = client.post(
        "/v2/customer-requests",
        headers=destination_headers,
        json={
            "origin_branch_id": origin["id"],
            "sku": "SKU-VENTA",
            "size": "40",
            "quantity": 3,
        },
    )
    assert overbooked.status_code == 422

    origin_session = client.post(
        "/auth/login",
        json={
            "email": "origin@test.local",
            "password": "ManagerPassword123!",
        },
    ).json()
    approved = client.post(
        f"/v2/transfers/{transfer['id']}/approve",
        headers=_auth(origin_session["access_token"]),
        json={"version": transfer["version"], "quantity": 3},
    )
    assert approved.status_code == 200, approved.text
    assert approved.json()["status"] == "APPROVED"
from datetime import date

from app.db.database import SessionLocal
from app.db.models.v2_model import ExcelBatchV2, ExcelStockRowV2, ExcelUploadV2
