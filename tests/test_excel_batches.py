import io
from datetime import datetime, timedelta, timezone
from pathlib import Path

from openpyxl import Workbook, load_workbook

from app.db.database import SessionLocal
from app.db.models.v2_model import (
    BranchV2,
    ExcelCatalogRowV2,
    ExcelSaleRowV2,
    TransferV2,
    UserV2,
)
from app.services.excel_batch_service import (
    _active_commitments,
    _excel_datetime,
    _working_days_through_freight_cycles,
)


def test_excel_datetime_removes_timezone_without_changing_instant():
    source = datetime(
        2026,
        8,
        6,
        17,
        30,
        tzinfo=timezone(timedelta(hours=-3)),
    )

    converted = _excel_datetime(source)

    assert converted == datetime(2026, 8, 6, 20, 30)
    assert converted.tzinfo is None


def _login(client, email="owner@test.local", password="OwnerPassword123!"):
    response = client.post(
        "/auth/login",
        json={"email": email, "password": password},
    )
    assert response.status_code == 200, response.text
    return response.json()


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _xlsx(headers, rows):
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(headers)
    for row in rows:
        sheet.append(row)
    output = io.BytesIO()
    workbook.save(output)
    return output.getvalue()


def test_real_gonnet_headers_and_returns_are_imported_as_net_demand(client):
    owner = _login(client)
    headers = _auth(owner["access_token"])
    batch = client.post(
        "/v2/excel-batches",
        headers=headers,
        json={
            "mode": "CENTRALIZED",
            "period_from": "2026-07-21",
            "period_to": "2026-07-27",
        },
    ).json()
    sales = _xlsx(
        [
            "sucursal",
            "disciplina",
            "rubro",
            "codigo de barras",
            "id item",
            "descripcion",
            "talles",
            "cantidad",
            "importe",
        ],
        [
            [
                "14-Outlet Gonnet",
                "CASUAL",
                "02-CALZADO",
                "SKU-REAL",
                1001,
                "Producto de línea",
                8.5,
                2,
                200000,
            ],
            [
                "14-Outlet Gonnet",
                "CASUAL",
                "02-CALZADO",
                "SKU-REAL",
                1001,
                "Producto de línea",
                8.5,
                -1,
                -100000,
            ],
            [
                "14-Outlet Gonnet",
                "CASUAL",
                "02-CALZADO",
                "SKU-ONLY-RETURN",
                1002,
                "Producto devuelto",
                9,
                -1,
                -90000,
            ],
        ],
    )

    response = client.post(
        f"/v2/excel-batches/{batch['id']}/sales",
        headers=headers,
        files={"file": ("venta gonnet 27.07.xlsx", sales)},
    )

    assert response.status_code == 201, response.text
    payload = response.json()
    assert payload["row_count"] == 2
    assert payload["errors"] == [
        {
            "severity": "WARNING",
            "code": "RETURNS_NETTED",
            "message": (
                "Se descontaron 2 unidades devueltas en 2 filas. "
                "Las variantes con saldo negativo se tomaron como demanda cero."
            ),
            "return_rows": 2,
            "returned_units": 2,
            "negative_variants_clamped": 1,
        }
    ]
    with SessionLocal() as db:
        rows = {
            row.sku: row.units_sold
            for row in db.query(ExcelSaleRowV2)
            .filter(ExcelSaleRowV2.batch_id == batch["id"])
            .all()
        }
    assert rows == {"SKU-REAL": 1, "SKU-ONLY-RETURN": 0}


def test_real_stock_layout_reports_missing_branch_and_size(client):
    owner = _login(client)
    headers = _auth(owner["access_token"])
    batch = client.post(
        "/v2/excel-batches",
        headers=headers,
        json={
            "mode": "CENTRALIZED",
            "period_from": "2026-07-21",
            "period_to": "2026-07-27",
        },
    ).json()
    stock = _xlsx(
        [
            "RUBRO",
            "DSPL",
            "G-1",
            "MARCA",
            "CÓDIGO",
            "ARTÍCULO",
            "DESCRIPCION",
            "Stk",
        ],
        [
            [
                "CALZADO",
                "RUNNING",
                "Producto de Línea",
                "Adidas",
                "ADI-REAL",
                1001,
                "Zapatilla real",
                25,
            ]
        ],
    )

    response = client.post(
        f"/v2/excel-batches/{batch['id']}/stock",
        headers=headers,
        files={"file": ("Stock al 1 julio.xlsx", stock)},
    )

    assert response.status_code == 422
    detail = response.json()["detail"]
    assert detail["message"] == (
        "Faltan columnas obligatorias en el archivo de stock"
    )
    assert {item["field"] for item in detail["errors"]} == {
        "branch",
        "size",
    }


def test_real_stock_layout_is_accepted_as_optional_product_master(client):
    owner = _login(client)
    headers = _auth(owner["access_token"])
    batch = client.post(
        "/v2/excel-batches",
        headers=headers,
        json={
            "mode": "CENTRALIZED",
            "period_from": "2026-07-21",
            "period_to": "2026-07-27",
        },
    ).json()
    catalog = _xlsx(
        ["RUBRO", "DSPL", "G-1", "G-2", "LST", "PVP", "DDUV", "MARCA", "CODIGO", "ARTICULO", "DESCRIPCION", "Stk"],
        [
            ["CALZADO", "RUNNING", "LÃNEA", "%%%", "1", 120000, 999999, "Adidas", "ADI-1", 1001, "Zapatilla", 25],
            ["ACCESORIOS", "TRAINING", "LÃNEA", "", "1", 15000, 30, "2M", None, 187301, "Banda", 1],
        ],
    )
    uploaded = client.post(
        f"/v2/excel-batches/{batch['id']}/catalog",
        headers=headers,
        files={"file": ("Stock al 1 julio 2026.xlsx", catalog)},
    )
    assert uploaded.status_code == 201, uploaded.text
    detail = client.get(
        f"/v2/excel-batches/{batch['id']}", headers=headers
    ).json()
    assert detail["has_catalog_snapshot"] is True
    assert detail["catalog_snapshot_at"].startswith("2026-07-01")
    with SessionLocal() as db:
        rows = db.query(ExcelCatalogRowV2).filter_by(batch_id=batch["id"]).all()
        row = next(item for item in rows if item.sku == "ADI-1")
        assert row.sku == "ADI-1"
        assert row.source_item_id == "1001"
        assert row.days_since_last_sale is None
        assert row.total_stock == 25
        assert any(item.sku == "TS:187301" for item in rows)


def test_sparse_wide_stock_avoids_zero_rows(client):
    owner = _login(client)
    headers = _auth(owner["access_token"])
    batch = client.post(
        "/v2/excel-batches",
        headers=headers,
        json={
            "mode": "CENTRALIZED",
            "period_from": "2026-07-21",
            "period_to": "2026-07-27",
        },
    ).json()
    stock = _xlsx(
        ["COD_BARRA", "TALLE", "Deposito", "Calle 12", "Gonnet"],
        [["SKU-MATRIX", 42, 4, 0, 2]],
    )
    uploaded = client.post(
        f"/v2/excel-batches/{batch['id']}/stock",
        headers=headers,
        files={"file": ("stock_matricial.xlsx", stock)},
    )
    assert uploaded.status_code == 201, uploaded.text
    assert uploaded.json()["row_count"] == 2


def test_coverage_uses_each_branch_working_calendar():
    start = datetime(2026, 8, 9).date()  # domingo
    six_days = _working_days_through_freight_cycles(
        start=start,
        working_days=[0, 1, 2, 3, 4, 5],
        shipment_weekdays={0, 2, 4},
        cycles=1,
    )
    seven_days = _working_days_through_freight_cycles(
        start=start,
        working_days=[0, 1, 2, 3, 4, 5, 6],
        shipment_weekdays={0, 2, 4},
        cycles=1,
    )
    assert six_days == 1
    assert seven_days == 2


def test_active_transfers_reserve_only_the_unreceived_quantity(client):
    _login(client)
    with SessionLocal() as db:
        origin = db.query(BranchV2).filter_by(code="DEPOSITO").one()
        destination = db.query(BranchV2).filter_by(code="CALLE_12").one()
        owner = db.query(UserV2).filter_by(email="owner@test.local").one()
        db.add(
            TransferV2(
                origin_branch_id=origin.id,
                destination_branch_id=destination.id,
                sku="SKU-COMMITTED",
                size="42",
                transfer_type="CUSTOMER_REQUEST",
                status="PARTIALLY_RECEIVED",
                fulfillment_status="COMPLETE",
                needed_quantity=4,
                requested_quantity=4,
                approved_quantity=4,
                dispatched_quantity=4,
                received_quantity=1,
                created_by_id=owner.id,
            )
        )
        db.commit()
        outgoing, incoming = _active_commitments(db)
        assert outgoing[(origin.id, "SKU-COMMITTED", "42")] == 3
        assert incoming[(destination.id, "SKU-COMMITTED", "42")] == 3


def test_zero_quantity_with_amount_is_reported_as_commercial_adjustment(client):
    owner = _login(client)
    headers = _auth(owner["access_token"])
    batch = client.post(
        "/v2/excel-batches",
        headers=headers,
        json={
            "mode": "CENTRALIZED",
            "period_from": "2026-07-21",
            "period_to": "2026-07-27",
        },
    ).json()
    sales = _xlsx(
        [
            "sucursal",
            "codigo de barras",
            "talles",
            "cantidad",
            "importe",
        ],
        [["14-Outlet Gonnet", "SKU-AJUSTE", "UNI", 0, -2500]],
    )

    response = client.post(
        f"/v2/excel-batches/{batch['id']}/sales",
        headers=headers,
        files={"file": ("ventas.xlsx", sales)},
    )

    assert response.status_code == 201, response.text
    warning = response.json()["errors"][0]
    assert warning["code"] == "ZERO_QUANTITY_ROWS"
    assert warning["zero_quantity_rows"] == 1
    assert warning["nonzero_amount_rows"] == 1


def test_outlet_marker_in_real_description_blocks_line_branch(client):
    owner = _login(client)
    headers = _auth(owner["access_token"])
    batch = client.post(
        "/v2/excel-batches",
        headers=headers,
        json={
            "mode": "CENTRALIZED",
            "period_from": "2026-07-21",
            "period_to": "2026-07-27",
        },
    ).json()
    sales = _xlsx(
        [
            "sucursal",
            "codigo de barras",
            "descripcion",
            "talles",
            "cantidad",
        ],
        [["Calle 12", "SKU-OUTLET-DESC", "%%%Producto", 40, 3]],
    )
    stock = _xlsx(
        ["SUCURSAL", "COD_BARRA", "TALLE", "Cantidad"],
        [
            ["Deposito", "SKU-OUTLET-DESC", 40, 5],
            ["Calle 12", "SKU-OUTLET-DESC", 40, 0],
        ],
    )
    sales_response = client.post(
        f"/v2/excel-batches/{batch['id']}/sales",
        headers=headers,
        files={"file": ("ventas.xlsx", sales)},
    )
    stock_response = client.post(
        f"/v2/excel-batches/{batch['id']}/stock",
        headers=headers,
        files={"file": ("stock.xlsx", stock)},
    )
    assert sales_response.status_code == 201, sales_response.text
    assert stock_response.status_code == 201, stock_response.text

    analysis = client.post(
        f"/v2/excel-batches/{batch['id']}/analyze",
        headers=headers,
    )

    assert analysis.status_code == 201, analysis.text
    payload = analysis.json()
    assert payload["recommendations"] == []
    assert payload["needs"][0]["fulfillment_status"] == (
        "BLOCKED_OUTLET_POLICY"
    )


def test_catalog_contains_real_locations(client):
    session = _login(client)
    response = client.get(
        "/v2/branches",
        headers=_auth(session["access_token"]),
    )
    assert response.status_code == 200
    branches = {item["code"]: item for item in response.json()}
    assert len(branches) == 22
    assert branches["CALLE_8"]["accepts_adult"] is False
    assert branches["GONNET"]["working_days"] == [0, 1, 2, 3, 4, 5, 6]
    assert branches["GONNET"]["kids_profile"] == "FULL_DEPARTMENT"
    assert branches["CALLE_12"]["demand_weight"] == 1.15
    assert branches["DEPOSITO"]["is_selling"] is False
    assert branches["ECOMMERCE"]["sales_channel"] == "ONLINE"


def test_admin_can_create_warehouse_but_not_admin(client):
    owner = _login(client)
    headers = _auth(owner["access_token"])
    users_page = client.get(
        "/v2/users/page?page=1&page_size=1&search=owner",
        headers=headers,
    )
    assert users_page.status_code == 200, users_page.text
    assert users_page.json()["total"] == 1
    assert users_page.json()["items"][0]["email"] == "owner@test.local"
    created_admin = client.post(
        "/v2/users",
        headers=headers,
        json={
            "email": "admin-excel@test.local",
            "password": "AdminPassword123!",
            "first_name": "Admin",
            "last_name": "Excel",
            "role": "COMPANY_ADMIN",
        },
    )
    assert created_admin.status_code == 201
    admin = _login(
        client,
        "admin-excel@test.local",
        "AdminPassword123!",
    )
    warehouse = client.post(
        "/v2/users",
        headers=_auth(admin["access_token"]),
        json={
            "email": "deposito-excel@test.local",
            "password": "WarehousePassword123!",
            "first_name": "Usuario",
            "last_name": "Deposito",
            "role": "WAREHOUSE",
        },
    )
    assert warehouse.status_code == 201, warehouse.text
    forbidden = client.post(
        "/v2/users",
        headers=_auth(admin["access_token"]),
        json={
            "email": "admin-2@test.local",
            "password": "AdminPassword123!",
            "first_name": "Otro",
            "last_name": "Admin",
            "role": "COMPANY_ADMIN",
        },
    )
    assert forbidden.status_code == 403


def test_centralized_excel_batch_generates_f8_and_analysis(client):
    owner = _login(client)
    headers = _auth(owner["access_token"])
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

    sales = _xlsx(
        [
            "SUCURSAL",
            "GENERO",
            "CATEGORIA",
            "COD_BARRA",
            "1",
            "2",
            "3",
            "4",
            "5",
            "6",
            "Talle",
            "MARCA",
            "SISTEMA_TALLE",
        ],
        [
            [
                "Calle 12",
                "HOMBRE",
                "02-CALZADO",
                "SKU-EXCEL-1",
                1,
                1,
                0,
                1,
                0,
                1,
                42,
                "Adidas",
                "UK",
            ]
        ],
    )
    uploaded_sales = client.post(
        f"/v2/excel-batches/{batch_id}/sales",
        headers=headers,
        files={
            "file": (
                "ventas_empresa.xlsx",
                sales,
                "application/vnd.openxmlformats-officedocument."
                "spreadsheetml.sheet",
            )
        },
    )
    assert uploaded_sales.status_code == 201, uploaded_sales.text

    stock = _xlsx(
        [
            "SUCURSAL",
            "GENERO",
            "CATEGORIA",
            "COD_BARRA",
            "Talle",
            "Cantidad",
            "MARCA",
            "SISTEMA_TALLE",
            "FECHA_CORTE",
        ],
        [
            [
                "Deposito",
                "HOMBRE",
                "02-CALZADO",
                "SKU-EXCEL-1",
                42,
                3,
                "Adidas",
                "UK",
                datetime(2026, 8, 12),
            ],
            [
                "Calle 12",
                "HOMBRE",
                "02-CALZADO",
                "SKU-EXCEL-1",
                42,
                0,
                "Adidas",
                "UK",
                datetime(2026, 8, 12),
            ],
        ],
    )
    uploaded_stock = client.post(
        f"/v2/excel-batches/{batch_id}/stock",
        headers=headers,
        files={
            "file": (
                "stock_empresa.xlsx",
                stock,
                "application/vnd.openxmlformats-officedocument."
                "spreadsheetml.sheet",
            )
        },
    )
    assert uploaded_stock.status_code == 201, uploaded_stock.text
    detail = client.get(
        f"/v2/excel-batches/{batch_id}",
        headers=headers,
    ).json()
    assert detail["status"] == "READY"

    analysis = client.post(
        f"/v2/excel-batches/{batch_id}/analyze",
        headers=headers,
    )
    assert analysis.status_code == 201, analysis.text
    payload = analysis.json()
    assert payload["batch"]["status"] == "COMPLETED"
    assert payload["metrics"]["unidades_asignadas"] == 3
    assert payload["metrics"]["unidades_sin_resolver"] == 3
    assert payload["recommendations"][0]["origin"] == "DEPOSITO"
    assert payload["recommendations"][0]["destination"] == "CALLE_12"

    dashboard = client.get(
        "/v2/intelligence/dashboard",
        headers=headers,
    )
    assert dashboard.status_code == 200, dashboard.text
    intelligence = dashboard.json()
    assert intelligence["scope"] == "GLOBAL"
    assert intelligence["batch"]["id"] == batch_id
    assert intelligence["metrics"]["health_score"] == 50
    assert intelligence["metrics"]["unresolved_units"] == 3
    assert intelligence["branches"][0]["branch_code"] == "CALLE_12"
    assert intelligence["alerts"][0]["reason_code"] == (
        "INSUFFICIENT_NETWORK_STOCK"
    )
    assert intelligence["alerts"][0]["recommendation"]

    paged_batches = client.get(
        "/v2/excel-batches/page?page=1&page_size=1&status=COMPLETED",
        headers=headers,
    )
    assert paged_batches.status_code == 200, paged_batches.text
    assert paged_batches.json()["total"] == 1
    assert len(paged_batches.json()["items"]) == 1

    paged_alerts = client.get(
        (
            "/v2/intelligence/alerts/page?page=1&page_size=1"
            f"&batch_id={batch_id}&search=SKU-EXCEL-1"
        ),
        headers=headers,
    )
    assert paged_alerts.status_code == 200, paged_alerts.text
    assert paged_alerts.json()["total"] == 1
    assert paged_alerts.json()["items"][0]["sku"] == "SKU-EXCEL-1"

    paged_products = client.get(
        (
            "/v2/intelligence/products/page?page=1&page_size=1"
            f"&batch_id={batch_id}&status=UNRESOLVED"
        ),
        headers=headers,
    )
    assert paged_products.status_code == 200, paged_products.text
    assert paged_products.json()["total"] == 1
    assert paged_products.json()["items"][0]["residual_quantity"] == 3

    editable_f8 = client.get(
        f"/v2/excel-batches/{batch_id}/recommendations",
        headers=headers,
    )
    assert editable_f8.status_code == 200, editable_f8.text
    recommendation = editable_f8.json()["rows"][0]

    paged_f8 = client.get(
        (
            f"/v2/excel-batches/{batch_id}/recommendations/page"
            "?page=1&page_size=1&search=SKU-EXCEL-1"
        ),
        headers=headers,
    )
    assert paged_f8.status_code == 200, paged_f8.text
    assert paged_f8.json()["total"] == 1
    assert paged_f8.json()["items"][0]["id"] == recommendation["id"]
    assert editable_f8.json()["editable"] is True
    assert recommendation["quantity"] == 3
    assert recommendation["max_quantity"] == 3
    preaccepted = client.post(
        f"/v2/excel-batches/{batch_id}/accept",
        headers=headers,
    )
    assert preaccepted.status_code == 200, preaccepted.text
    reduced = client.patch(
        f"/v2/excel-batches/{batch_id}/recommendations/{recommendation['id']}",
        headers=headers,
        json={"quantity": 2},
    )
    assert reduced.status_code == 200, reduced.text
    assert reduced.json()["rows"][0]["quantity"] == 2
    invalidated = client.get(
        f"/v2/excel-batches/{batch_id}", headers=headers
    ).json()
    assert invalidated["accepted_at"] is None
    assert invalidated["accepted_revision"] is None
    restored = client.patch(
        f"/v2/excel-batches/{batch_id}/recommendations/{recommendation['id']}",
        headers=headers,
        json={"quantity": 3},
    )
    assert restored.status_code == 200, restored.text
    assert restored.json()["rows"][0]["quantity"] == 3

    branch_id = next(
        item["id"]
        for item in client.get("/v2/branches", headers=headers).json()
        if item["code"] == "CALLE_12"
    )
    manager_created = client.post(
        "/v2/users",
        headers=headers,
        json={
            "email": "encargado-calle12@test.local",
            "password": "BranchPassword123!",
            "first_name": "Encargado",
            "last_name": "Calle 12",
            "role": "BRANCH_MANAGER",
            "branch_id": branch_id,
        },
    )
    assert manager_created.status_code == 201, manager_created.text
    accepted = client.post(
        f"/v2/excel-batches/{batch_id}/accept",
        headers=headers,
    )
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["accepted_revision"] == accepted.json()["f8_revision"]
    distributed = client.post(
        f"/v2/excel-batches/{batch_id}/distribute",
        headers=headers,
    )
    assert distributed.status_code == 200, distributed.text
    locked_f8 = client.patch(
        f"/v2/excel-batches/{batch_id}/recommendations/{recommendation['id']}",
        headers=headers,
        json={"quantity": 2},
    )
    assert locked_f8.status_code == 409
    manager = _login(
        client,
        "encargado-calle12@test.local",
        "BranchPassword123!",
    )
    branch_dashboard = client.get(
        "/v2/intelligence/dashboard",
        headers=_auth(manager["access_token"]),
    )
    assert branch_dashboard.status_code == 200, branch_dashboard.text
    branch_intelligence = branch_dashboard.json()
    assert branch_intelligence["scope"] == "BRANCH"
    assert [item["branch_code"] for item in branch_intelligence["branches"]] == [
        "CALLE_12"
    ]
    assert {
        item["branch_code"] for item in branch_intelligence["alerts"]
    } == {"CALLE_12"}

    exported = client.get(
        f"/v2/excel-batches/{batch_id}/f8.xlsx",
        headers=headers,
    )
    assert exported.status_code == 200, exported.text
    workbook = load_workbook(io.BytesIO(exported.content), data_only=True)
    assert workbook.sheetnames == [
        "F8",
        "CURVA_TALLES",
        "ANALISIS",
        "LOGISTICA",
        "RESUMEN",
    ]
    assert workbook["F8"]["A2"].value == "Depósito"
    assert workbook["F8"]["F2"].value == "Calle 12"
    assert workbook["F8"]["H2"].value == 3
    assert workbook["F8"]["K2"].value == "UK"
    assert workbook["CURVA_TALLES"]["M1"].value == "42"
    assert workbook["CURVA_TALLES"]["N2"].value == 3


def test_distributed_upload_is_scoped_to_manager_branch(client):
    owner = _login(client)
    owner_headers = _auth(owner["access_token"])
    branches = client.get(
        "/v2/branches",
        headers=owner_headers,
    ).json()
    calle_12 = next(
        item for item in branches if item["code"] == "CALLE_12"
    )
    manager_created = client.post(
        "/v2/users",
        headers=owner_headers,
        json={
            "email": "manager-12@test.local",
            "password": "ManagerPassword123!",
            "first_name": "Encargado",
            "last_name": "Doce",
            "role": "BRANCH_MANAGER",
            "branch_id": calle_12["id"],
        },
    )
    assert manager_created.status_code == 201
    manager = _login(
        client,
        "manager-12@test.local",
        "ManagerPassword123!",
    )
    batch = client.post(
        "/v2/excel-batches",
        headers=owner_headers,
        json={
            "mode": "DISTRIBUTED",
            "period_from": "2026-07-20",
            "period_to": "2026-07-25",
            "expected_branch_codes": ["CALLE_12"],
        },
    ).json()
    requested = client.get(
        "/v2/notifications",
        headers=_auth(manager["access_token"]),
    )
    assert requested.status_code == 200
    assert {
        item["notification_type"]
        for item in requested.json()
    } == {"SALES_REQUESTED"}
    sales = _xlsx(
        ["SUCURSAL", "COD_BARRA", "CANT_VENDIDA", "Talle"],
        [["Calle 12", "SKU-DISTRIBUIDO", 2, 40]],
    )
    response = client.post(
        f"/v2/excel-batches/{batch['id']}/sales",
        headers=_auth(manager["access_token"]),
        files={"file": ("ventas.xlsx", sales)},
    )
    assert response.status_code == 201, response.text
    assert response.json()["branch_code"] == "CALLE_12"

    forbidden_stock = client.post(
        f"/v2/excel-batches/{batch['id']}/stock",
        headers=_auth(manager["access_token"]),
        files={"file": ("stock.xlsx", sales)},
    )
    assert forbidden_stock.status_code == 403

    branch_template = client.get(
        "/v2/excel-batches/templates/sales-branch",
        headers=_auth(manager["access_token"]),
    )
    assert branch_template.status_code == 200
    assert branch_template.content.startswith(b"PK")
    forbidden_template = client.get(
        "/v2/excel-batches/templates/stock",
        headers=_auth(manager["access_token"]),
    )
    assert forbidden_template.status_code == 403


def test_outlet_policy_uses_ts_groups_and_real_gonnet_alias(client):
    owner = _login(client)
    headers = _auth(owner["access_token"])
    batch = client.post(
        "/v2/excel-batches",
        headers=headers,
        json={
            "mode": "CENTRALIZED",
            "period_from": "2026-07-20",
            "period_to": "2026-07-25",
        },
    ).json()
    sales = _xlsx(
        [
            "SUCURSAL",
            "COD_BARRA",
            "CANT_VENDIDA",
            "Talle",
            "Grupo 1",
        ],
        [
            [
                "14-Outlet Gonnet",
                "SKU-LINEA-COMUN",
                4,
                42,
                "Producto de Línea",
            ],
            [
                "Calle 12",
                "SKU-OUTLET",
                3,
                40,
                "Producto Outlet",
            ],
        ],
    )
    stock = _xlsx(
        [
            "SUCURSAL",
            "COD_BARRA",
            "Talle",
            "Cantidad",
            "Grupo 1",
        ],
        [
            ["Deposito", "SKU-LINEA-COMUN", 42, 4, "Producto de Línea"],
            [
                "14-Outlet Gonnet",
                "SKU-LINEA-COMUN",
                42,
                0,
                "Producto de Línea",
            ],
            ["Deposito", "SKU-OUTLET", 40, 5, "Producto Outlet"],
            ["Calle 12", "SKU-OUTLET", 40, 0, "Producto Outlet"],
        ],
    )
    sales_response = client.post(
        f"/v2/excel-batches/{batch['id']}/sales",
        headers=headers,
        files={"file": ("ventas.xlsx", sales)},
    )
    stock_response = client.post(
        f"/v2/excel-batches/{batch['id']}/stock",
        headers=headers,
        files={"file": ("stock.xlsx", stock)},
    )
    assert sales_response.status_code == 201, sales_response.text
    assert stock_response.status_code == 201, stock_response.text

    analysis = client.post(
        f"/v2/excel-batches/{batch['id']}/analyze",
        headers=headers,
    )
    assert analysis.status_code == 201, analysis.text
    payload = analysis.json()
    assert {
        (item["origin"], item["destination"], item["sku"])
        for item in payload["recommendations"]
    } == {("DEPOSITO", "GONNET", "SKU-LINEA-COMUN")}
    blocked = next(
        item
        for item in payload["needs"]
        if item["sku"] == "SKU-OUTLET"
    )
    assert blocked["branch"] == "CALLE_12"
    assert blocked["fulfillment_status"] == "BLOCKED_OUTLET_POLICY"
    assert payload["metrics"]["productos_bloqueados_politica_outlet"] == 1


def test_optional_sales_period_validation_rejects_mismatched_file(client):
    owner = _login(client)
    headers = _auth(owner["access_token"])
    batch = client.post(
        "/v2/excel-batches",
        headers=headers,
        json={
            "mode": "CENTRALIZED",
            "period_from": "2026-07-20",
            "period_to": "2026-07-25",
            "enforce_sales_period": True,
        },
    )
    assert batch.status_code == 201, batch.text
    batch_id = batch.json()["id"]

    missing_period = _xlsx(
        ["SUCURSAL", "COD_BARRA", "CANT_VENDIDA", "TALLE"],
        [["Calle 12", "SKU-PERIODO", 2, 40]],
    )
    rejected = client.post(
        f"/v2/excel-batches/{batch_id}/sales",
        headers=headers,
        files={"file": ("ventas_sin_periodo.xlsx", missing_period)},
    )
    assert rejected.status_code == 422
    assert "period_from" in rejected.text
    assert "period_to" in rejected.text

    matching_period = _xlsx(
        [
            "SUCURSAL",
            "COD_BARRA",
            "CANT_VENDIDA",
            "TALLE",
            "PERIODO_DESDE",
            "PERIODO_HASTA",
        ],
        [
            [
                "Calle 12",
                "SKU-PERIODO",
                2,
                40,
                "2026-07-20",
                "2026-07-25",
            ]
        ],
    )
    accepted = client.post(
        f"/v2/excel-batches/{batch_id}/sales",
        headers=headers,
        files={"file": ("ventas_periodo.xlsx", matching_period)},
    )
    assert accepted.status_code == 201, accepted.text


def test_distribution_is_idempotent_and_targets_branch_notifications(client):
    owner = _login(client)
    owner_headers = _auth(owner["access_token"])
    branches = client.get(
        "/v2/branches",
        headers=owner_headers,
    ).json()
    calle_12 = next(
        item for item in branches if item["code"] == "CALLE_12"
    )

    manager_created = client.post(
        "/v2/users",
        headers=owner_headers,
        json={
            "email": "manager-distribution@test.local",
            "password": "ManagerPassword123!",
            "first_name": "Encargado",
            "last_name": "Distribucion",
            "role": "BRANCH_MANAGER",
            "branch_id": calle_12["id"],
        },
    )
    assert manager_created.status_code == 201, manager_created.text
    manager = _login(
        client,
        "manager-distribution@test.local",
        "ManagerPassword123!",
    )

    warehouse_created = client.post(
        "/v2/users",
        headers=owner_headers,
        json={
            "email": "warehouse-distribution@test.local",
            "password": "WarehousePassword123!",
            "first_name": "Equipo",
            "last_name": "Deposito",
            "role": "WAREHOUSE",
        },
    )
    assert warehouse_created.status_code == 201, warehouse_created.text
    warehouse = _login(
        client,
        "warehouse-distribution@test.local",
        "WarehousePassword123!",
    )

    batch = client.post(
        "/v2/excel-batches",
        headers=owner_headers,
        json={
            "mode": "CENTRALIZED",
            "period_from": "2026-07-20",
            "period_to": "2026-07-25",
        },
    )
    assert batch.status_code == 201, batch.text
    batch_id = batch.json()["id"]

    sales = _xlsx(
        ["SUCURSAL", "COD_BARRA", "CANT_VENDIDA", "TALLE"],
        [["Gonnet", "SKU-DISTRIBUTION", 4, 42]],
    )
    stock = _xlsx(
        ["SUCURSAL", "COD_BARRA", "TALLE", "CANTIDAD"],
        [
            ["Calle 12", "SKU-DISTRIBUTION", 42, 5],
            ["Gonnet", "SKU-DISTRIBUTION", 42, 0],
        ],
    )
    uploaded_sales = client.post(
        f"/v2/excel-batches/{batch_id}/sales",
        headers=owner_headers,
        files={"file": ("ventas.xlsx", sales)},
    )
    uploaded_stock = client.post(
        f"/v2/excel-batches/{batch_id}/stock",
        headers=owner_headers,
        files={"file": ("stock.xlsx", stock)},
    )
    assert uploaded_sales.status_code == 201, uploaded_sales.text
    assert uploaded_stock.status_code == 201, uploaded_stock.text

    analyzed = client.post(
        f"/v2/excel-batches/{batch_id}/analyze",
        headers=owner_headers,
    )
    assert analyzed.status_code == 201, analyzed.text
    assert client.get(
        "/v2/transfers",
        headers=owner_headers,
    ).json() == []

    blocked_distribution = client.post(
        f"/v2/excel-batches/{batch_id}/distribute",
        headers=owner_headers,
    )
    assert blocked_distribution.status_code == 409
    accepted = client.post(
        f"/v2/excel-batches/{batch_id}/accept",
        headers=owner_headers,
    )
    assert accepted.status_code == 200, accepted.text
    distributed = client.post(
        f"/v2/excel-batches/{batch_id}/distribute",
        headers=owner_headers,
    )
    assert distributed.status_code == 200, distributed.text
    assert distributed.json()["transfers_created"] == 1
    assert distributed.json()["total_transfers"] == 1
    assert distributed.json()["batch"]["distributed_at"] is not None

    repeated = client.post(
        f"/v2/excel-batches/{batch_id}/distribute",
        headers=owner_headers,
    )
    assert repeated.status_code == 200, repeated.text
    assert repeated.json()["transfers_created"] == 0
    assert repeated.json()["total_transfers"] == 1

    branch_transfers = client.get(
        "/v2/transfers",
        headers=_auth(manager["access_token"]),
    )
    assert branch_transfers.status_code == 200
    assert len(branch_transfers.json()) == 1
    assert branch_transfers.json()[0]["origin_branch"] == "Calle 12"
    branch_transfers_page = client.get(
        "/v2/transfers/page?page=1&page_size=1&view=PREPARE&search=SKU",
        headers=_auth(manager["access_token"]),
    )
    assert branch_transfers_page.status_code == 200
    assert branch_transfers_page.json()["total"] == 1
    assert len(branch_transfers_page.json()["items"]) == 1

    branch_notifications = client.get(
        "/v2/notifications",
        headers=_auth(manager["access_token"]),
    )
    assert branch_notifications.status_code == 200
    branch_notifications_page = client.get(
        "/v2/notifications/page?page=1&page_size=1&unread_only=true",
        headers=_auth(manager["access_token"]),
    )
    assert branch_notifications_page.status_code == 200
    assert branch_notifications_page.json()["total"] >= 1
    assert {
        item["notification_type"]
        for item in branch_notifications.json()
    } == {"PREPARATION_REQUESTED"}
    branch_notification_id = branch_notifications.json()[0]["id"]
    unread = client.get(
        "/v2/notifications/unread-count",
        headers=_auth(manager["access_token"]),
    )
    assert unread.status_code == 200
    assert unread.json() == {"count": 1}
    marked = client.put(
        f"/v2/notifications/{branch_notification_id}/read",
        headers=_auth(manager["access_token"]),
    )
    assert marked.status_code == 200
    assert marked.json()["is_read"] is True

    warehouse_notifications = client.get(
        "/v2/notifications",
        headers=_auth(warehouse["access_token"]),
    )
    assert warehouse_notifications.status_code == 200
    assert {
        item["notification_type"]
        for item in warehouse_notifications.json()
    } == {"BATCH_DISTRIBUTED"}
    marked_all = client.put(
        "/v2/notifications/read-all",
        headers=_auth(warehouse["access_token"]),
    )
    assert marked_all.status_code == 204


def test_generated_templates_are_accepted_by_importer(client):
    owner = _login(client)
    headers = _auth(owner["access_token"])
    batch = client.post(
        "/v2/excel-batches",
        headers=headers,
        json={
            "mode": "CENTRALIZED",
            "period_from": "2026-07-20",
            "period_to": "2026-07-25",
        },
    ).json()
    template_dir = (
        Path(__file__).parents[1]
        / "data"
        / "templates"
        / "v2"
    )
    sales = (
        template_dir / "Plantilla_Ventas_Consolidada.xlsx"
    ).read_bytes()
    stock = (
        template_dir / "Plantilla_Stock_Empresa.xlsx"
    ).read_bytes()
    sales_response = client.post(
        f"/v2/excel-batches/{batch['id']}/sales",
        headers=headers,
        files={"file": ("ventas.xlsx", sales)},
    )
    stock_response = client.post(
        f"/v2/excel-batches/{batch['id']}/stock",
        headers=headers,
        files={"file": ("stock.xlsx", stock)},
    )
    assert sales_response.status_code == 201, sales_response.text
    assert stock_response.status_code == 201, stock_response.text
    detail = client.get(
        f"/v2/excel-batches/{batch['id']}",
        headers=headers,
    ).json()
    assert detail["status"] == "READY"
