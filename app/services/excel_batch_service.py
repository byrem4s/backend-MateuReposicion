from __future__ import annotations

import hashlib
import io
import json
import math
import re
import unicodedata
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from sqlalchemy import and_, or_
from sqlalchemy.orm import Session

from app.core.authorization import UserRole
from app.core.branch_catalog import resolve_branch_code
from app.core.product_rules import (
    normalize_size,
    normalize_size_system,
    size_sort_key,
)
from app.db.models.v2_model import (
    AnalysisRunV2,
    BranchV2,
    ExcelBatchV2,
    ExcelCatalogRowV2,
    ExcelSaleRowV2,
    ExcelStockRowV2,
    ExcelUploadV2,
    RecommendationV2,
    TransferV2,
    UserNotificationV2,
    UserV2,
)
from app.engine.v2_optimizer import (
    ALGORITHM_VERSION,
    DemandNeed,
    RecentTransfer,
    SupplyPosition,
    optimize_replenishment,
)
from app.services.audit_service import record_audit
from app.services.v2_notification_service import (
    MANAGEMENT_ROLES,
    notify_branch_managers,
    notify_roles,
)
from app.services.v2_transfer_service import create_transfer
from app.services.v2_rule_service import (
    get_allocation_rules,
    get_rule_map,
)


MAX_FILE_BYTES = 25 * 1024 * 1024
MAX_ROWS = 250_000
MANAGER_ROLES = {
    UserRole.SYSTEM_OWNER.value,
    UserRole.COMPANY_ADMIN.value,
}
TEMPLATE_DIRECTORY = (
    Path(__file__).resolve().parents[2]
    / "data"
    / "templates"
    / "v2"
)
TEMPLATE_FILES = {
    "sales-branch": "Plantilla_Ventas_Sucursal.xlsx",
    "sales-centralized": "Plantilla_Ventas_Consolidada.xlsx",
    "stock": "Plantilla_Stock_Empresa.xlsx",
}


class WorkbookInputError(ValueError):
    def __init__(self, message: str, errors: list[dict] | None = None):
        super().__init__(message)
        self.errors = errors or []


def get_template_workbook(
    *,
    actor: UserV2,
    template_key: str,
) -> tuple[str, bytes]:
    filename = TEMPLATE_FILES.get(template_key)
    if filename is None:
        raise LookupError("La plantilla solicitada no existe")
    if actor.role not in MANAGER_ROLES:
        if not (
            actor.role == UserRole.BRANCH_MANAGER.value
            and template_key == "sales-branch"
        ):
            raise PermissionError(
                "Tu rol no puede descargar esta plantilla"
            )
    path = TEMPLATE_DIRECTORY / filename
    try:
        content = path.read_bytes()
    except FileNotFoundError as error:
        raise RuntimeError(
            "La plantilla no está disponible en el servidor"
        ) from error
    return filename, content


HEADER_ALIASES = {
    "branch": {
        "SUCURSAL",
        "SUCURSAL_CODIGO",
        "CODIGO_SUCURSAL",
        "LOCAL",
        "TIENDA",
    },
    "sku": {
        "SKU",
        "COD_BARRA",
        "CODIGO_DE_BARRAS",
        "CODIGO",
        "CODIGO_ARTICULO",
        "ARTICULO",
        "BARCODE",
    },
    "size": {"TALLE", "TALLES", "TALLA", "SIZE"},
    "size_system": {
        "SISTEMA_TALLE",
        "SISTEMA_DE_TALLE",
        "ESCALA_TALLE",
        "CURVA_TALLE",
        "SIZE_SYSTEM",
        "TALLE_SISTEMA",
    },
    "units_sold": {
        "CANT_VENDIDA",
        "CANTIDAD_VENDIDA",
        "UNIDADES_VENDIDAS",
        "VENTAS",
        "VENDIDO",
        "CANTIDAD",
    },
    "sales_amount": {"IMPORTE", "MONTO", "TOTAL_VENTA"},
    "item_id": {"ID_ITEM", "ID_ARTICULO", "ARTICULO_ID", "ARTICULO"},
    "days_with_stock": {
        "DIAS_CON_STOCK",
        "DIAS_STOCK",
        "DIAS_DISPONIBLE",
    },
    "physical_stock": {
        "CANTIDAD",
        "STOCK",
        "STOCK_FISICO",
        "STOCK_ACTUAL",
        "DISPONIBLE",
        "STK",
    },
    "reserved_stock": {"STOCK_RESERVADO", "RESERVADO"},
    "inbound_stock": {
        "STOCK_ENTRANTE",
        "STOCK_EN_TRANSITO_ENTRANTE",
        "EN_TRANSITO_ENTRANTE",
    },
    "outbound_stock": {
        "STOCK_SALIENTE",
        "STOCK_EN_TRANSITO_SALIENTE",
        "EN_TRANSITO_SALIENTE",
    },
    "brand": {"MARCA", "BRAND"},
    "category": {"CATEGORIA", "RUBRO", "CATEGORY"},
    "discipline": {"DISCIPLINA", "LINEA", "DSPL"},
    "gender": {"GENERO", "SEXO", "GENDER", "S_RB"},
    "group_1": {
        "GRUPO_1",
        "GRUPO1",
        "GROUP_1",
        "GROUP1",
        "G_1",
    },
    "group_2": {
        "GRUPO_2",
        "GRUPO2",
        "GROUP_2",
        "GROUP2",
        "G_2",
    },
    "group_3": {"GRUPO_3", "GRUPO3", "GROUP_3", "GROUP3", "G_3"},
    "price_list": {"LISTA", "LISTA_PRECIO", "LST"},
    "retail_price": {"PVP", "PRECIO", "PRECIO_VENTA"},
    "days_since_last_sale": {"DDUV", "DIAS_DESDE_ULTIMA_VENTA"},
    "description": {"DESCRIPCION", "DESCRIPCION_ARTICULO", "DETALLE"},
    "snapshot_at": {"FECHA_CORTE", "FECHA_STOCK", "STOCK_AL"},
    "period_from": {
        "PERIODO_DESDE",
        "FECHA_DESDE",
        "VENTAS_DESDE",
    },
    "period_to": {
        "PERIODO_HASTA",
        "FECHA_HASTA",
        "VENTAS_HASTA",
    },
}


def create_batch(
    db: Session,
    *,
    actor: UserV2,
    mode: str,
    period_from: date,
    period_to: date,
    enforce_sales_period: bool,
    expected_branch_codes: list[str] | None,
) -> ExcelBatchV2:
    _require_manager(actor)
    mode = mode.strip().upper()
    if mode not in {"DISTRIBUTED", "CENTRALIZED"}:
        raise ValueError("Modo de carga inexistente")

    if mode == "DISTRIBUTED":
        expected = _resolve_expected_codes(db, expected_branch_codes)
    else:
        expected = []

    batch = ExcelBatchV2(
        mode=mode,
        status="DRAFT",
        period_from=period_from,
        period_to=period_to,
        enforce_sales_period=enforce_sales_period,
        expected_branch_codes=expected,
        created_by_id=actor.id,
    )
    db.add(batch)
    db.flush()
    record_audit(
        db,
        actor_user_id=actor.id,
        action="EXCEL_BATCH_CREATED",
        entity_type="EXCEL_BATCH",
        entity_id=batch.id,
        payload={
            "mode": mode,
            "period_from": period_from.isoformat(),
            "period_to": period_to.isoformat(),
            "enforce_sales_period": enforce_sales_period,
            "expected_branch_codes": expected,
        },
    )
    if mode == "DISTRIBUTED":
        branches = (
            db.query(BranchV2)
            .filter(BranchV2.code.in_(expected))
            .all()
        )
        for branch in branches:
            notify_branch_managers(
                db,
                branch_id=branch.id,
                notification_type="SALES_REQUESTED",
                title="Nueva estadística solicitada",
                message=(
                    f"Cargá el Excel de ventas del {period_from:%d/%m/%Y} "
                    f"al {period_to:%d/%m/%Y} para {branch.name}."
                ),
                batch_id=batch.id,
                dedupe_suffix=f"batch:{batch.id}:sales-request:{branch.id}",
            )
    db.commit()
    db.refresh(batch)
    return batch


def get_batch_for_actor(
    db: Session,
    *,
    actor: UserV2,
    batch_id: int,
) -> ExcelBatchV2:
    batch = db.get(ExcelBatchV2, batch_id)
    if batch is None:
        raise LookupError("Lote de Excel inexistente")
    if actor.role == UserRole.BRANCH_MANAGER.value:
        branch = db.get(BranchV2, actor.branch_id)
        if (
            branch is None
            or batch.mode != "DISTRIBUTED"
            or branch.code not in (batch.expected_branch_codes or [])
        ):
            raise PermissionError("El lote no corresponde a tu sucursal")
    elif actor.role not in MANAGER_ROLES:
        raise PermissionError("No tenés acceso a los lotes de Excel")
    return batch


def list_batches_for_actor(
    db: Session,
    *,
    actor: UserV2,
) -> list[ExcelBatchV2]:
    rows = (
        db.query(ExcelBatchV2)
        .order_by(ExcelBatchV2.created_at.desc())
        .all()
    )
    if actor.role == UserRole.BRANCH_MANAGER.value:
        branch = db.get(BranchV2, actor.branch_id)
        if branch is None:
            return []
        rows = [
            row
            for row in rows
            if (
                row.mode == "DISTRIBUTED"
                and branch.code in (row.expected_branch_codes or [])
            )
        ]
    elif actor.role not in MANAGER_ROLES:
        raise PermissionError("No tenés acceso a los lotes de Excel")
    return rows


def list_batches_page(
    db: Session,
    *,
    actor: UserV2,
    page: int,
    page_size: int,
    search: str | None = None,
    status: str | None = None,
    mode: str | None = None,
) -> tuple[list[ExcelBatchV2], int]:
    rows = list_batches_for_actor(db, actor=actor)
    normalized_search = (search or "").strip().casefold()
    normalized_status = (status or "").strip().upper()
    normalized_mode = (mode or "").strip().upper()
    if normalized_search:
        rows = [
            row for row in rows
            if normalized_search in " ".join((
                row.public_id,
                row.period_from.isoformat(),
                row.period_to.isoformat(),
                row.status,
                row.mode,
            )).casefold()
        ]
    if normalized_status:
        if normalized_status == "DISTRIBUTED":
            rows = [row for row in rows if row.distributed_at is not None]
        elif normalized_status == "UNDISTRIBUTED":
            rows = [
                row for row in rows
                if row.completed_at is not None and row.distributed_at is None
            ]
        else:
            rows = [row for row in rows if row.status == normalized_status]
    if normalized_mode:
        rows = [row for row in rows if row.mode == normalized_mode]
    total = len(rows)
    start = (page - 1) * page_size
    return rows[start:start + page_size], total


def import_sales_file(
    db: Session,
    *,
    actor: UserV2,
    batch: ExcelBatchV2,
    filename: str,
    content: bytes,
    branch_code: str | None,
) -> ExcelUploadV2:
    if batch.status == "PROCESSING":
        raise RuntimeError("El lote se está procesando")

    if batch.distributed_at is not None:
        raise RuntimeError(
            "El F8 ya fue distribuido y sus archivos no pueden reemplazarse"
        )

    selected_branch: BranchV2 | None = None
    if batch.mode == "CENTRALIZED":
        _require_manager(actor)
        if branch_code:
            raise ValueError(
                "El archivo centralizado no admite una sucursal fija"
            )
        scope_key = "SALES:ALL"
    else:
        selected_branch = _sales_upload_branch(
            db,
            actor=actor,
            batch=batch,
            branch_code=branch_code,
        )
        scope_key = f"SALES:{selected_branch.code}"

    raw_rows, file_hash, warnings = _read_sales_rows(
        db,
        filename=filename,
        content=content,
        selected_branch=selected_branch,
        centralized=batch.mode == "CENTRALIZED",
        enforce_period=batch.enforce_sales_period,
        period_from=batch.period_from,
        period_to=batch.period_to,
    )
    if batch.mode == "CENTRALIZED":
        unexpected = sorted(
            {
                row["branch"].code
                for row in raw_rows
                if not row["branch"].is_selling
            }
        )
        if unexpected:
            raise WorkbookInputError(
                "El reporte de ventas contiene ubicaciones que no venden",
                [
                    {
                        "field": "SUCURSAL",
                        "message": f"{code} no es una sucursal de venta",
                    }
                    for code in unexpected
                ],
            )

    upload = _replace_upload(
        db,
        batch=batch,
        actor=actor,
        file_type="SALES",
        scope_key=scope_key,
        branch=selected_branch,
        filename=filename,
        file_hash=file_hash,
        row_count=len(raw_rows),
    )
    upload.errors = warnings
    if selected_branch is None:
        db.query(ExcelSaleRowV2).filter(
            ExcelSaleRowV2.batch_id == batch.id
        ).delete(synchronize_session=False)
    else:
        db.query(ExcelSaleRowV2).filter(
            ExcelSaleRowV2.batch_id == batch.id,
            ExcelSaleRowV2.branch_id == selected_branch.id,
        ).delete(synchronize_session=False)

    for row in raw_rows:
        db.add(
            ExcelSaleRowV2(
                batch_id=batch.id,
                upload_id=upload.id,
                branch_id=row["branch"].id,
                source_item_id=row["source_item_id"],
                sku=row["sku"],
                size=row["size"],
                size_system=row["size_system"],
                units_sold=row["units_sold"],
                gross_units_sold=row["gross_units_sold"],
                returned_units=row["returned_units"],
                net_sales_amount=row["net_sales_amount"],
                days_with_stock=row["days_with_stock"],
                brand=row["brand"],
                category=row["category"],
                discipline=row["discipline"],
                gender=row["gender"],
                group_1=row["group_1"],
                group_2=row["group_2"],
                group_3=row["group_3"],
                price_list=row["price_list"],
                retail_price=row["retail_price"],
                days_since_last_sale=row["days_since_last_sale"],
                description=row["description"],
                source_row=row["source_row"],
            )
        )
    _invalidate_analysis(batch)
    _refresh_batch_status(db, batch)
    _audit_upload(db, actor, batch, upload)
    uploaded_for = (
        selected_branch.name
        if selected_branch is not None
        else "toda la empresa"
    )
    notify_roles(
        db,
        roles=MANAGEMENT_ROLES,
        notification_type="SALES_UPLOADED",
        title="Ventas recibidas",
        message=(
            f"Se validó la estadística de {uploaded_for} "
            f"({upload.row_count} filas)."
        ),
        batch_id=batch.id,
        dedupe_suffix=f"batch:{batch.id}:sales-upload:{scope_key}",
    )
    db.commit()
    db.refresh(upload)
    return upload


def import_stock_file(
    db: Session,
    *,
    actor: UserV2,
    batch: ExcelBatchV2,
    filename: str,
    content: bytes,
) -> ExcelUploadV2:
    _require_manager(actor)
    if batch.status == "PROCESSING":
        raise RuntimeError("El lote se está procesando")
    if batch.distributed_at is not None:
        raise RuntimeError(
            "El F8 ya fue distribuido y sus archivos no pueden reemplazarse"
        )
    raw_rows, file_hash, snapshot_at = _read_stock_rows(
        db,
        filename=filename,
        content=content,
    )
    upload = _replace_upload(
        db,
        batch=batch,
        actor=actor,
        file_type="STOCK",
        scope_key="STOCK:ALL",
        branch=None,
        filename=filename,
        file_hash=file_hash,
        row_count=len(raw_rows),
    )
    db.query(ExcelStockRowV2).filter(
        ExcelStockRowV2.batch_id == batch.id
    ).delete(synchronize_session=False)
    for row in raw_rows:
        db.add(
            ExcelStockRowV2(
                batch_id=batch.id,
                upload_id=upload.id,
                branch_id=row["branch"].id,
                source_item_id=row["source_item_id"],
                sku=row["sku"],
                size=row["size"],
                size_system=row["size_system"],
                physical_stock=row["physical_stock"],
                reserved_stock=row["reserved_stock"],
                inbound_stock=row["inbound_stock"],
                outbound_stock=row["outbound_stock"],
                brand=row["brand"],
                category=row["category"],
                discipline=row["discipline"],
                gender=row["gender"],
                group_1=row["group_1"],
                group_2=row["group_2"],
                group_3=row["group_3"],
                price_list=row["price_list"],
                retail_price=row["retail_price"],
                days_since_last_sale=row["days_since_last_sale"],
                description=row["description"],
                source_row=row["source_row"],
            )
        )
    batch.stock_snapshot_at = snapshot_at or datetime.now(timezone.utc)
    _invalidate_analysis(batch)
    _refresh_batch_status(db, batch)
    _audit_upload(db, actor, batch, upload)
    db.commit()
    db.refresh(upload)
    return upload


def import_catalog_file(
    db: Session,
    *,
    actor: UserV2,
    batch: ExcelBatchV2,
    filename: str,
    content: bytes,
) -> ExcelUploadV2:
    """Importa el maestro agregado de TS sin multiplicarlo por talle/local.

    Este archivo enriquece el anÃ¡lisis comercial, pero no reemplaza el stock
    por variante que el motor necesita para prometer movimientos fÃ­sicos.
    """
    _require_manager(actor)
    if batch.status == "PROCESSING":
        raise RuntimeError("El lote se estÃ¡ procesando")
    if batch.distributed_at is not None:
        raise RuntimeError("El F8 ya fue distribuido")
    rows, file_hash, snapshot_at = _read_catalog_rows(
        filename=filename,
        content=content,
    )
    upload = _replace_upload(
        db,
        batch=batch,
        actor=actor,
        file_type="CATALOG",
        scope_key="CATALOG:ALL",
        branch=None,
        filename=filename,
        file_hash=file_hash,
        row_count=len(rows),
    )
    db.query(ExcelCatalogRowV2).filter(
        ExcelCatalogRowV2.batch_id == batch.id
    ).delete(synchronize_session=False)
    for row in rows:
        db.add(
            ExcelCatalogRowV2(
                batch_id=batch.id,
                upload_id=upload.id,
                **row,
            )
        )
    batch.catalog_snapshot_at = snapshot_at or datetime.now(timezone.utc)
    _invalidate_analysis(batch)
    _refresh_batch_status(db, batch)
    _audit_upload(db, actor, batch, upload)
    db.commit()
    db.refresh(upload)
    return upload


def analyze_batch(
    db: Session,
    *,
    actor: UserV2,
    batch: ExcelBatchV2,
) -> dict:
    _require_manager(actor)
    _refresh_batch_status(db, batch)
    if batch.status != "READY":
        detail = batch.error_summary or "El lote todavía no está completo"
        raise RuntimeError(detail)

    batch.status = "PROCESSING"
    batch.error_summary = None
    db.flush()
    try:
        result, detail_rows, metrics, blocked_needs = _calculate_analysis(
            db,
            batch,
        )
        payload_hash = _batch_input_hash(db, batch)
        run = AnalysisRunV2(
            status="COMPLETED",
            algorithm_version=result.algorithm_version,
            rule_snapshot=get_rule_map(db),
            input_hash=payload_hash,
            source_updated_at=batch.stock_snapshot_at,
            created_by_id=actor.id,
        )
        db.add(run)
        db.flush()

        recommendation_ids: list[int] = []
        for recommendation in result.recommendations:
            row = RecommendationV2(
                run_id=run.id,
                origin_branch=recommendation.origin,
                destination_branch=recommendation.destination,
                sku=recommendation.sku,
                size=recommendation.size,
                needed_quantity=recommendation.needed_quantity,
                recommended_quantity=recommendation.quantity,
                fulfillment_status=recommendation.fulfillment_status,
                priority_score=recommendation.priority_score,
                reason=recommendation.reason,
            )
            db.add(row)
            db.flush()
            recommendation_ids.append(row.id)

        needs = [
            item.__dict__
            for item in result.needs
        ] + blocked_needs
        recommendations = []
        for index, item in enumerate(result.recommendations):
            data = item.__dict__.copy()
            data["id"] = recommendation_ids[index]
            recommendations.append(data)

        batch.run_id = run.id
        batch.status = "COMPLETED"
        batch.completed_at = datetime.now(timezone.utc)
        batch.f8_revision = max(batch.f8_revision or 0, 0) + 1
        batch.accepted_revision = None
        batch.accepted_at = None
        batch.accepted_by_id = None
        batch.analysis_snapshot = {
            "metrics": metrics,
            "details": detail_rows,
            "needs": needs,
        }
        unresolved = metrics["unidades_sin_resolver"]
        notify_roles(
            db,
            roles=MANAGEMENT_ROLES,
            notification_type="ANALYSIS_READY",
            title="F8 listo para revisar",
            message=(
                f"El período {batch.period_from:%d/%m}–{batch.period_to:%d/%m} "
                f"generó {metrics['movimientos_f8']} movimientos y "
                f"{unresolved} unidades sin resolver."
            ),
            severity="WARNING" if unresolved else "INFO",
            batch_id=batch.id,
            dedupe_suffix=f"batch:{batch.id}:analysis-ready",
        )
        record_audit(
            db,
            actor_user_id=actor.id,
            action="EXCEL_BATCH_ANALYZED",
            entity_type="EXCEL_BATCH",
            entity_id=batch.id,
            payload={
                "run_id": run.id,
                "recommendations": len(recommendations),
                "input_hash": payload_hash,
            },
        )
        db.commit()
        db.refresh(batch)
        return {
            "algorithm_version": result.algorithm_version,
            "run_id": run.id,
            "recommendations": recommendations,
            "needs": needs,
            "metrics": metrics,
        }
    except Exception as error:
        db.rollback()
        batch = db.get(ExcelBatchV2, batch.id)
        batch.status = "FAILED"
        batch.error_summary = str(error)
        db.commit()
        raise


def distribute_batch(
    db: Session,
    *,
    actor: UserV2,
    batch: ExcelBatchV2,
) -> dict:
    _require_manager(actor)
    if batch.status != "COMPLETED" or batch.run_id is None:
        raise RuntimeError(
            "Primero generá y revisá el F8 antes de distribuirlo"
        )
    if (
        batch.accepted_at is None
        or batch.accepted_revision != batch.f8_revision
    ):
        raise RuntimeError(
            "Aceptá el F8 vigente antes de distribuirlo"
        )

    recommendations = (
        db.query(RecommendationV2)
        .filter(RecommendationV2.run_id == batch.run_id)
        .order_by(RecommendationV2.id.asc())
        .all()
    )
    recommendation_ids = [item.id for item in recommendations]
    existing_by_recommendation = {
        item.recommendation_id: item
        for item in (
            db.query(TransferV2)
            .filter(TransferV2.recommendation_id.in_(recommendation_ids))
            .all()
            if recommendation_ids
            else []
        )
    }
    if batch.distributed_at is not None:
        return {
            "transfers_created": 0,
            "total_transfers": len(existing_by_recommendation),
        }

    branches = {
        branch.code: branch
        for branch in db.query(BranchV2).filter(BranchV2.active.is_(True)).all()
    }
    created = 0
    tasks_by_origin: dict[int, int] = defaultdict(int)
    tasks_by_destination: dict[int, int] = defaultdict(int)
    for recommendation in recommendations:
        if recommendation.id in existing_by_recommendation:
            transfer = existing_by_recommendation[recommendation.id]
        else:
            origin = branches.get(recommendation.origin_branch)
            destination = branches.get(recommendation.destination_branch)
            if origin is None or destination is None:
                raise RuntimeError(
                    "Una recomendación referencia una sucursal inexistente"
                )
            transfer = create_transfer(
                db,
                actor=actor,
                origin_branch_id=origin.id,
                destination_branch_id=destination.id,
                sku=recommendation.sku,
                size=recommendation.size,
                needed_quantity=recommendation.needed_quantity,
                requested_quantity=recommendation.recommended_quantity,
                recommendation_id=recommendation.id,
                commit=False,
            )
            existing_by_recommendation[recommendation.id] = transfer
            created += 1
        tasks_by_origin[transfer.origin_branch_id] += 1
        tasks_by_destination[transfer.destination_branch_id] += 1

    for branch_id, task_count in tasks_by_origin.items():
        branch = db.get(BranchV2, branch_id)
        if branch is None:
            continue
        notify_branch_managers(
            db,
            branch_id=branch_id,
            notification_type="PREPARATION_REQUESTED",
            title="Nuevo pedido para preparar",
            message=(
                f"El F8 asignó {task_count} movimiento"
                f"{'s' if task_count != 1 else ''} a {branch.name}. "
                "Revisalos en Envíos."
            ),
            batch_id=batch.id,
            dedupe_suffix=f"batch:{batch.id}:preparation:{branch_id}",
        )

    for branch_id, task_count in tasks_by_destination.items():
        branch = db.get(BranchV2, branch_id)
        if branch is None:
            continue
        notify_branch_managers(
            db,
            branch_id=branch_id,
            notification_type="INCOMING_TRANSFER",
            title="Productos asignados para recibir",
            message=(
                f"El F8 asignó {task_count} movimiento"
                f"{'s' if task_count != 1 else ''} hacia {branch.name}. "
                "Ya podés seguirlos en Envíos."
            ),
            batch_id=batch.id,
            dedupe_suffix=f"batch:{batch.id}:incoming:{branch_id}",
        )

    notify_roles(
        db,
        roles={UserRole.WAREHOUSE.value},
        notification_type="BATCH_DISTRIBUTED",
        title="F8 listo para coordinar",
        message=(
            f"Se distribuyeron {len(existing_by_recommendation)} movimientos "
            f"del período {batch.period_from:%d/%m}–{batch.period_to:%d/%m}."
        ),
        batch_id=batch.id,
        dedupe_suffix=f"batch:{batch.id}:warehouse-distribution",
    )
    batch.distributed_at = datetime.now(timezone.utc)
    batch.distributed_by_id = actor.id
    record_audit(
        db,
        actor_user_id=actor.id,
        action="EXCEL_BATCH_DISTRIBUTED",
        entity_type="EXCEL_BATCH",
        entity_id=batch.id,
        payload={
            "transfers_created": created,
            "total_transfers": len(existing_by_recommendation),
        },
    )
    db.commit()
    db.refresh(batch)
    return {
        "transfers_created": created,
        "total_transfers": len(existing_by_recommendation),
    }


def serialize_batch(db: Session, batch: ExcelBatchV2) -> dict:
    uploads = (
        db.query(ExcelUploadV2)
        .filter(ExcelUploadV2.batch_id == batch.id)
        .order_by(ExcelUploadV2.created_at.asc())
        .all()
    )
    branches = {
        branch.id: branch
        for branch in db.query(BranchV2).all()
    }
    uploaded = sorted(
        {
            branches[item.branch_id].code
            for item in uploads
            if (
                item.file_type == "SALES"
                and item.branch_id in branches
                and item.status == "VALID"
            )
        }
    )
    expected = sorted(batch.expected_branch_codes or [])
    missing = (
        sorted(set(expected) - set(uploaded))
        if batch.mode == "DISTRIBUTED"
        else []
    )
    return {
        "id": batch.id,
        "public_id": batch.public_id,
        "mode": batch.mode,
        "status": batch.status,
        "period_from": batch.period_from,
        "period_to": batch.period_to,
        "enforce_sales_period": batch.enforce_sales_period,
        "expected_branch_codes": expected,
        "uploaded_branch_codes": uploaded,
        "missing_branch_codes": missing,
        "has_stock_snapshot": any(
            item.file_type == "STOCK" and item.status == "VALID"
            for item in uploads
        ),
        "stock_snapshot_at": batch.stock_snapshot_at,
        "has_catalog_snapshot": any(
            item.file_type == "CATALOG" and item.status == "VALID"
            for item in uploads
        ),
        "catalog_snapshot_at": batch.catalog_snapshot_at,
        "run_id": batch.run_id,
        "error_summary": batch.error_summary,
        "created_by_id": batch.created_by_id,
        "created_at": batch.created_at,
        "completed_at": batch.completed_at,
        "f8_revision": batch.f8_revision or 0,
        "accepted_revision": batch.accepted_revision,
        "accepted_at": batch.accepted_at,
        "accepted_by_id": batch.accepted_by_id,
        "distributed_at": batch.distributed_at,
        "distributed_by_id": batch.distributed_by_id,
        "updated_at": batch.updated_at,
        "uploads": [
            {
                "id": item.id,
                "file_type": item.file_type,
                "scope_key": item.scope_key,
                "branch_code": (
                    branches[item.branch_id].code
                    if item.branch_id in branches
                    else None
                ),
                "original_filename": item.original_filename,
                "sha256": item.sha256,
                "row_count": item.row_count,
                "status": item.status,
                "errors": item.errors or [],
                "uploaded_by_id": item.uploaded_by_id,
                "created_at": item.created_at,
                "updated_at": item.updated_at,
            }
            for item in uploads
        ],
    }


def list_f8_recommendations(
    db: Session,
    *,
    actor: UserV2,
    batch: ExcelBatchV2,
) -> dict:
    _require_manager(actor)
    _require_completed_batch(batch)
    return _serialize_f8_recommendations(db, batch)


def list_f8_recommendations_page(
    db: Session,
    *,
    actor: UserV2,
    batch: ExcelBatchV2,
    page: int,
    page_size: int,
    search: str | None = None,
    origin: str | None = None,
    destination: str | None = None,
    fulfillment_status: str | None = None,
    source_type: str | None = None,
) -> dict:
    _require_manager(actor)
    _require_completed_batch(batch)
    query = db.query(RecommendationV2).filter(
        RecommendationV2.run_id == batch.run_id
    )
    normalized_search = (search or "").strip()
    if normalized_search:
        pattern = f"%{normalized_search}%"
        query = query.filter(or_(
            RecommendationV2.sku.ilike(pattern),
            RecommendationV2.size.ilike(pattern),
            RecommendationV2.origin_branch.ilike(pattern),
            RecommendationV2.destination_branch.ilike(pattern),
            RecommendationV2.reason.ilike(pattern),
        ))
    if origin:
        query = query.filter(
            RecommendationV2.origin_branch == origin.strip().upper()
        )
    if destination:
        query = query.filter(
            RecommendationV2.destination_branch == destination.strip().upper()
        )
    if fulfillment_status:
        query = query.filter(
            RecommendationV2.fulfillment_status
            == fulfillment_status.strip().upper()
        )
    if source_type:
        query = query.filter(
            RecommendationV2.source_type == source_type.strip().upper()
        )
    total = query.count()
    rows = (
        query.order_by(
            RecommendationV2.destination_branch.asc(),
            RecommendationV2.sku.asc(),
            RecommendationV2.size.asc(),
            RecommendationV2.origin_branch.asc(),
        )
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    total_pages = (total + page_size - 1) // page_size if total else 0
    context = _f8_page_context(db, batch, rows)
    return {
        "editable": batch.distributed_at is None,
        "items": [
            _serialize_f8_recommendation(db, batch, row, context=context)
            for row in rows
        ],
        "page": page,
        "page_size": page_size,
        "total": total,
        "total_pages": total_pages,
        "has_next": page < total_pages,
        "has_previous": page > 1 and total_pages > 0,
    }


def accept_f8(
    db: Session,
    *,
    actor: UserV2,
    batch: ExcelBatchV2,
) -> ExcelBatchV2:
    _require_manager(actor)
    _require_completed_batch(batch)
    if batch.distributed_at is not None:
        raise RuntimeError("El F8 ya fue distribuido")
    batch.accepted_at = datetime.now(timezone.utc)
    batch.accepted_by_id = actor.id
    batch.accepted_revision = batch.f8_revision
    record_audit(
        db,
        actor_user_id=actor.id,
        action="F8_ACCEPTED",
        entity_type="EXCEL_BATCH",
        entity_id=batch.id,
        payload={"f8_revision": batch.f8_revision},
    )
    db.commit()
    db.refresh(batch)
    return batch


def delete_draft_batch(
    db: Session,
    *,
    actor: UserV2,
    batch: ExcelBatchV2,
) -> None:
    _require_manager(actor)
    if batch.status != "DRAFT" or batch.run_id is not None:
        raise RuntimeError("Solo se puede borrar una reposición EN CARGA")
    upload_ids = [
        row[0]
        for row in db.query(ExcelUploadV2.id)
        .filter(ExcelUploadV2.batch_id == batch.id)
        .all()
    ]
    db.query(ExcelSaleRowV2).filter(
        ExcelSaleRowV2.batch_id == batch.id
    ).delete(synchronize_session=False)
    db.query(ExcelStockRowV2).filter(
        ExcelStockRowV2.batch_id == batch.id
    ).delete(synchronize_session=False)
    db.query(ExcelCatalogRowV2).filter(
        ExcelCatalogRowV2.batch_id == batch.id
    ).delete(synchronize_session=False)
    if upload_ids:
        db.query(ExcelUploadV2).filter(
            ExcelUploadV2.id.in_(upload_ids)
        ).delete(synchronize_session=False)
    db.query(UserNotificationV2).filter(
        UserNotificationV2.batch_id == batch.id
    ).delete(synchronize_session=False)
    batch_id = batch.id
    db.delete(batch)
    record_audit(
        db,
        actor_user_id=actor.id,
        action="EXCEL_BATCH_DELETED",
        entity_type="EXCEL_BATCH",
        entity_id=batch_id,
    )
    db.commit()


def manual_f8_options(
    db: Session,
    *,
    actor: UserV2,
    batch: ExcelBatchV2,
) -> dict:
    _require_manager(actor)
    _require_editable_batch(batch)
    branches = {
        branch.id: branch
        for branch in db.query(BranchV2)
        .filter(BranchV2.active.is_(True))
        .all()
    }
    variants = []
    for row in (
        db.query(ExcelStockRowV2)
        .filter(
            ExcelStockRowV2.batch_id == batch.id,
            ExcelStockRowV2.physical_stock > 0,
        )
        .order_by(
            ExcelStockRowV2.sku.asc(),
            ExcelStockRowV2.size.asc(),
        )
        .all()
    ):
        origin = branches.get(row.branch_id)
        if origin is None:
            continue
        available = _manual_available_quantity(
            db,
            batch,
            origin,
            row.sku,
            row.size,
        )
        if available <= 0:
            continue
        variants.append(
            {
                "origin": origin.code,
                "origin_name": origin.name,
                "sku": row.sku,
                "size": row.size,
                "description": row.description,
                "brand": row.brand,
                "category": row.category,
                "available_quantity": available,
            }
        )
    return {
        "variants": variants,
        "destinations": [
            {
                "code": branch.code,
                "name": branch.name,
                "is_outlet": branch.is_outlet,
            }
            for branch in sorted(branches.values(), key=lambda item: item.name)
            if not branch.is_depot or branch.is_selling
        ],
    }


def manual_f8_options_page(
    db: Session,
    *,
    actor: UserV2,
    batch: ExcelBatchV2,
    page: int,
    page_size: int,
    search: str | None = None,
    origin: str | None = None,
    category: str | None = None,
) -> dict:
    _require_manager(actor)
    _require_editable_batch(batch)
    branches = {
        branch.id: branch
        for branch in db.query(BranchV2)
        .filter(BranchV2.active.is_(True))
        .all()
    }
    query = db.query(ExcelStockRowV2).filter(
        ExcelStockRowV2.batch_id == batch.id,
        ExcelStockRowV2.physical_stock > 0,
    )
    normalized_search = (search or "").strip()
    if normalized_search:
        pattern = f"%{normalized_search}%"
        query = query.filter(or_(
            ExcelStockRowV2.sku.ilike(pattern),
            ExcelStockRowV2.size.ilike(pattern),
            ExcelStockRowV2.description.ilike(pattern),
            ExcelStockRowV2.brand.ilike(pattern),
        ))
    if origin:
        query = query.filter(
            ExcelStockRowV2.branch_id == _resolve_branch(db, origin).id
        )
    if category:
        query = query.filter(
            ExcelStockRowV2.category.ilike(f"%{category.strip()}%")
        )
    total = query.count()
    candidates = (
        query.order_by(
            ExcelStockRowV2.sku.asc(),
            ExcelStockRowV2.size.asc(),
            ExcelStockRowV2.branch_id.asc(),
        )
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    items = []
    for row in candidates:
        branch = branches.get(row.branch_id)
        if branch is None:
            continue
        available = _manual_available_quantity(db, batch, branch, row.sku, row.size)
        if available <= 0:
            continue
        items.append({
            "origin": branch.code,
            "origin_name": branch.name,
            "sku": row.sku,
            "size": row.size,
            "description": row.description,
            "brand": row.brand,
            "category": row.category,
            "available_quantity": available,
        })
    total_pages = (total + page_size - 1) // page_size if total else 0
    return {
        "items": items,
        "destinations": [
            {
                "code": branch.code,
                "name": branch.name,
                "is_outlet": branch.is_outlet,
            }
            for branch in sorted(branches.values(), key=lambda item: item.name)
            if not branch.is_depot or branch.is_selling
        ],
        "page": page,
        "page_size": page_size,
        "total": total,
        "total_pages": total_pages,
        "has_next": page < total_pages,
        "has_previous": page > 1 and total_pages > 0,
    }


def add_f8_recommendation(
    db: Session,
    *,
    actor: UserV2,
    batch: ExcelBatchV2,
    origin_code: str,
    destination_code: str,
    sku: str,
    size: str,
    quantity: int,
    serialize_result: bool = True,
) -> dict:
    _require_manager(actor)
    _require_editable_batch(batch)
    if quantity < 1:
        raise ValueError("La cantidad debe ser mayor que cero")
    origin = _resolve_branch(db, origin_code)
    destination = _resolve_branch(db, destination_code)
    if origin.id == destination.id:
        raise ValueError("El origen y el destino deben ser diferentes")
    if not origin.active or not destination.active:
        raise ValueError("El origen y el destino deben estar activos")
    sku = sku.strip()
    stock = (
        db.query(ExcelStockRowV2)
        .filter(
            ExcelStockRowV2.batch_id == batch.id,
            ExcelStockRowV2.branch_id == origin.id,
            ExcelStockRowV2.sku == sku,
        )
        .all()
    )
    matched_stock = next(
        (
            row for row in stock
            if row.size == normalize_size(
                size,
                category=row.category,
                gender=row.gender,
            )
        ),
        None,
    )
    if matched_stock is None:
        raise LookupError("El origen no tiene ese producto y talle en el stock cargado")
    size = matched_stock.size
    duplicate = (
        db.query(RecommendationV2)
        .filter(
            RecommendationV2.run_id == batch.run_id,
            RecommendationV2.origin_branch == origin.code,
            RecommendationV2.destination_branch == destination.code,
            RecommendationV2.sku == sku,
            RecommendationV2.size == size,
        )
        .first()
    )
    if duplicate is not None:
        raise ValueError("Ese movimiento ya existe; editá su cantidad")
    available = _manual_available_quantity(
        db,
        batch,
        origin,
        sku,
        size,
    )
    if quantity > available:
        raise ValueError(
            f"Solo quedan {available} unidad(es) disponibles después de "
            "descontar reservas y movimientos del F8"
        )
    snapshot = dict(batch.analysis_snapshot or {})
    details = [dict(item) for item in snapshot.get("details", [])]
    matched_need = next(
        (
            item for item in details
            if (item.get("branch"), item.get("sku"), item.get("size"))
            == (destination.code, sku, size)
        ),
        None,
    )
    needed = max(
        int(matched_need.get("needed_quantity") or 0)
        if matched_need else 0,
        quantity,
    )
    row = RecommendationV2(
        run_id=batch.run_id,
        origin_branch=origin.code,
        destination_branch=destination.code,
        sku=sku,
        size=size,
        needed_quantity=needed,
        recommended_quantity=quantity,
        fulfillment_status="COMPLETE" if quantity >= needed else "PARTIAL",
        priority_score=float(matched_need.get("priority_score") or 0)
        if matched_need else 0,
        reason=(
            f"{quantity} unidad(es) agregadas manualmente por "
            f"{actor.first_name} {actor.last_name}."
        ),
        source_type="MANUAL",
    )
    db.add(row)
    db.flush()
    if matched_need is None:
        details.append(
            {
                "branch": destination.code,
                "sku": sku,
                "size": size,
                "description": matched_stock.description,
                "brand": matched_stock.brand,
                "category": matched_stock.category,
                "gender": matched_stock.gender,
                "product_segment": "MANUAL_OVERRIDE",
                "needed_quantity": needed,
                "allocated_quantity": 0,
                "residual_quantity": needed,
                "fulfillment_status": "UNFILLED",
                "manual_override": True,
            }
        )
        batch.analysis_snapshot = {**snapshot, "details": details}
    _sync_need_snapshot(db, batch, (destination.code, sku, size))
    _mark_f8_changed(batch)
    record_audit(
        db,
        actor_user_id=actor.id,
        action="F8_RECOMMENDATION_ADDED",
        entity_type="RECOMMENDATION",
        entity_id=row.id,
        payload={
            "origin": origin.code,
            "destination": destination.code,
            "sku": sku,
            "size": size,
            "quantity": quantity,
            "available_before": available,
        },
    )
    db.commit()
    db.refresh(row)
    if serialize_result:
        return _serialize_f8_recommendations(db, batch)
    return _serialize_f8_recommendation(db, batch, row)


def update_f8_recommendation(
    db: Session,
    *,
    actor: UserV2,
    batch: ExcelBatchV2,
    recommendation_id: int,
    quantity: int,
    serialize_result: bool = True,
) -> dict:
    _require_manager(actor)
    _require_editable_batch(batch)
    recommendation = _batch_recommendation(
        db,
        batch=batch,
        recommendation_id=recommendation_id,
    )
    if quantity < 1:
        raise ValueError("La cantidad debe ser mayor que cero")
    maximum = _maximum_editable_quantity(db, batch, recommendation)
    if quantity > maximum:
        raise ValueError(
            f"La cantidad máxima validada para este movimiento es {maximum}"
        )
    previous = recommendation.recommended_quantity
    recommendation.recommended_quantity = quantity
    recommendation.reason = re.sub(
        r"^\d+ unidad\(es\)",
        f"{quantity} unidad(es)",
        recommendation.reason,
    )
    db.flush()
    _sync_edited_need(db, batch, recommendation)
    _mark_f8_changed(batch)
    record_audit(
        db,
        actor_user_id=actor.id,
        action="F8_RECOMMENDATION_UPDATED",
        entity_type="RECOMMENDATION",
        entity_id=recommendation.id,
        payload={"previous_quantity": previous, "quantity": quantity},
    )
    db.commit()
    db.refresh(batch)
    db.refresh(recommendation)
    if serialize_result:
        return _serialize_f8_recommendations(db, batch)
    return _serialize_f8_recommendation(db, batch, recommendation)


def remove_f8_recommendation(
    db: Session,
    *,
    actor: UserV2,
    batch: ExcelBatchV2,
    recommendation_id: int,
    serialize_result: bool = True,
) -> dict | None:
    _require_manager(actor)
    _require_editable_batch(batch)
    recommendation = _batch_recommendation(
        db,
        batch=batch,
        recommendation_id=recommendation_id,
    )
    need_key = (
        recommendation.destination_branch,
        recommendation.sku,
        recommendation.size,
    )
    record_audit(
        db,
        actor_user_id=actor.id,
        action="F8_RECOMMENDATION_REMOVED",
        entity_type="RECOMMENDATION",
        entity_id=recommendation.id,
        payload={
            "origin": recommendation.origin_branch,
            "destination": recommendation.destination_branch,
            "sku": recommendation.sku,
            "size": recommendation.size,
            "quantity": recommendation.recommended_quantity,
        },
    )
    db.delete(recommendation)
    db.flush()
    _sync_need_snapshot(db, batch, need_key)
    _mark_f8_changed(batch)
    db.commit()
    db.refresh(batch)
    if serialize_result:
        return _serialize_f8_recommendations(db, batch)
    return None


def _require_completed_batch(batch: ExcelBatchV2) -> None:
    if batch.status != "COMPLETED" or batch.run_id is None:
        raise RuntimeError("El lote todavía no tiene un F8 para revisar")


def _require_editable_batch(batch: ExcelBatchV2) -> None:
    _require_completed_batch(batch)
    if batch.distributed_at is not None:
        raise RuntimeError("El F8 distribuido ya no puede editarse")


def _mark_f8_changed(batch: ExcelBatchV2) -> None:
    batch.f8_revision = max(batch.f8_revision or 0, 0) + 1
    batch.accepted_revision = None
    batch.accepted_at = None
    batch.accepted_by_id = None


def _batch_recommendation(
    db: Session,
    *,
    batch: ExcelBatchV2,
    recommendation_id: int,
) -> RecommendationV2:
    recommendation = db.get(RecommendationV2, recommendation_id)
    if recommendation is None or recommendation.run_id != batch.run_id:
        raise LookupError("El movimiento no pertenece a este F8")
    return recommendation


def _serialize_f8_recommendations(
    db: Session,
    batch: ExcelBatchV2,
) -> dict:
    rows = (
        db.query(RecommendationV2)
        .filter(RecommendationV2.run_id == batch.run_id)
        .order_by(
            RecommendationV2.destination_branch.asc(),
            RecommendationV2.sku.asc(),
            RecommendationV2.size.asc(),
            RecommendationV2.origin_branch.asc(),
        )
        .all()
    )
    return {
        "editable": batch.distributed_at is None,
        "rows": [
            _serialize_f8_recommendation(db, batch, row)
            for row in rows
        ],
    }


def _serialize_f8_recommendation(
    db: Session,
    batch: ExcelBatchV2,
    row: RecommendationV2,
    context: dict | None = None,
) -> dict:
    return {
        "id": row.id,
        "origin": row.origin_branch,
        "destination": row.destination_branch,
        "sku": row.sku,
        "size": row.size,
        "quantity": row.recommended_quantity,
        "max_quantity": _maximum_editable_quantity(
            db,
            batch,
            row,
            context=context,
        ),
        "needed_quantity": row.needed_quantity,
        "fulfillment_status": row.fulfillment_status,
        "priority_score": row.priority_score,
        "reason": row.reason,
        "source_type": row.source_type or "ALGORITHM",
    }


def _maximum_editable_quantity(
    db: Session,
    batch: ExcelBatchV2,
    recommendation: RecommendationV2,
    context: dict | None = None,
) -> int:
    need_key = (
        recommendation.destination_branch,
        recommendation.sku,
        recommendation.size,
    )
    need_allocated = (
        context["need_allocated"].get(need_key, 0)
        if context is not None
        else sum(
            row.recommended_quantity
            for row in db.query(RecommendationV2)
            .filter(
                RecommendationV2.run_id == batch.run_id,
                RecommendationV2.destination_branch
                == recommendation.destination_branch,
                RecommendationV2.sku == recommendation.sku,
                RecommendationV2.size == recommendation.size,
            )
            .all()
        )
    )
    maximum_by_need = recommendation.recommended_quantity + max(
        recommendation.needed_quantity - need_allocated,
        0,
    )
    origin = (
        context["branches"].get(recommendation.origin_branch)
        if context is not None
        else db.query(BranchV2)
        .filter(BranchV2.code == recommendation.origin_branch)
        .first()
    )
    stock = None
    if origin is not None:
        stock_key = (origin.id, recommendation.sku, recommendation.size)
        stock = (
            context["stock"].get(stock_key)
            if context is not None
            else db.query(ExcelStockRowV2)
            .filter(
                ExcelStockRowV2.batch_id == batch.id,
                ExcelStockRowV2.branch_id == origin.id,
                ExcelStockRowV2.sku == recommendation.sku,
                ExcelStockRowV2.size == recommendation.size,
            )
            .first()
        )
    if stock is None:
        return max(recommendation.recommended_quantity, 1)
    if recommendation.source_type == "MANUAL":
        # La disponibilidad ya descuenta reservas, todo el F8 y transferencias
        # activas. Se suma la propia fila porque al editar puede conservarla.
        return max(
            recommendation.recommended_quantity
            + _manual_available_quantity(
                db,
                batch,
                origin,
                recommendation.sku,
                recommendation.size,
            ),
            recommendation.recommended_quantity,
            1,
        )
    reserve_match = re.search(
        r"Reserva del origen:\s*(\d+)",
        recommendation.reason,
        re.IGNORECASE,
    )
    reserve = int(reserve_match.group(1)) if reserve_match else 0
    transferable = max(
        stock.physical_stock
        - stock.reserved_stock
        - stock.outbound_stock
        - (
            context["commitments"]
            if context is not None
            else _active_commitments(db)[0]
        ).get(
            (origin.id, recommendation.sku, recommendation.size),
            0,
        )
        - reserve,
        0,
    )
    outgoing_key = (
        recommendation.origin_branch,
        recommendation.sku,
        recommendation.size,
    )
    outgoing = (
        context["outgoing"].get(outgoing_key, 0)
        if context is not None
        else sum(
            row.recommended_quantity
            for row in db.query(RecommendationV2)
            .filter(
                RecommendationV2.run_id == batch.run_id,
                RecommendationV2.origin_branch == recommendation.origin_branch,
                RecommendationV2.sku == recommendation.sku,
                RecommendationV2.size == recommendation.size,
            )
            .all()
        )
    )
    maximum_by_supply = (
        recommendation.recommended_quantity + max(transferable - outgoing, 0)
    )
    return max(
        min(maximum_by_need, maximum_by_supply),
        recommendation.recommended_quantity,
        1,
    )


def _f8_page_context(
    db: Session,
    batch: ExcelBatchV2,
    rows: list[RecommendationV2],
) -> dict:
    branches = {
        branch.code: branch
        for branch in db.query(BranchV2)
        .filter(
            BranchV2.code.in_({row.origin_branch for row in rows})
        )
        .all()
    }
    stock_conditions = []
    for row in rows:
        branch = branches.get(row.origin_branch)
        if branch is not None:
            stock_conditions.append(and_(
                ExcelStockRowV2.branch_id == branch.id,
                ExcelStockRowV2.sku == row.sku,
                ExcelStockRowV2.size == row.size,
            ))
    stock_rows = (
        db.query(ExcelStockRowV2)
        .filter(
            ExcelStockRowV2.batch_id == batch.id,
            or_(*stock_conditions),
        )
        .all()
        if stock_conditions
        else []
    )
    recommendation_rows = (
        db.query(RecommendationV2)
        .filter(RecommendationV2.run_id == batch.run_id)
        .all()
    )
    need_allocated: dict[tuple[str, str, str], int] = defaultdict(int)
    outgoing: dict[tuple[str, str, str], int] = defaultdict(int)
    for item in recommendation_rows:
        need_allocated[
            (item.destination_branch, item.sku, item.size)
        ] += item.recommended_quantity
        outgoing[
            (item.origin_branch, item.sku, item.size)
        ] += item.recommended_quantity
    return {
        "branches": branches,
        "stock": {
            (item.branch_id, item.sku, item.size): item for item in stock_rows
        },
        "need_allocated": need_allocated,
        "outgoing": outgoing,
        "commitments": _active_commitments(db)[0],
    }


def _manual_available_quantity(
    db: Session,
    batch: ExcelBatchV2,
    origin: BranchV2,
    sku: str,
    size: str,
) -> int:
    stock = (
        db.query(ExcelStockRowV2)
        .filter(
            ExcelStockRowV2.batch_id == batch.id,
            ExcelStockRowV2.branch_id == origin.id,
            ExcelStockRowV2.sku == sku,
            ExcelStockRowV2.size == size,
        )
        .first()
    )
    if stock is None:
        return 0
    reserve = 0 if origin.is_depot else _manual_branch_reserve(
        db,
        batch,
        origin,
        sku,
        size,
    )
    current_f8 = sum(
        row[0] or 0
        for row in db.query(RecommendationV2.recommended_quantity)
        .filter(
            RecommendationV2.run_id == batch.run_id,
            RecommendationV2.origin_branch == origin.code,
            RecommendationV2.sku == sku,
            RecommendationV2.size == size,
        )
        .all()
    )
    committed = _active_commitments(db)[0].get((origin.id, sku, size), 0)
    return max(
        stock.physical_stock
        - stock.reserved_stock
        - stock.outbound_stock
        - reserve
        - current_f8
        - committed,
        0,
    )


def _manual_branch_reserve(
    db: Session,
    batch: ExcelBatchV2,
    origin: BranchV2,
    sku: str,
    size: str,
) -> int:
    sale = (
        db.query(ExcelSaleRowV2)
        .filter(
            ExcelSaleRowV2.batch_id == batch.id,
            ExcelSaleRowV2.branch_id == origin.id,
            ExcelSaleRowV2.sku == sku,
            ExcelSaleRowV2.size == size,
        )
        .first()
    )
    rules = get_allocation_rules(db)
    if sale is None or sale.units_sold <= 0:
        return rules.low_demand_branch_reserve
    observed_days = max(
        sale.days_with_stock
        or _operating_days(batch.period_from, batch.period_to, origin.working_days),
        1,
    )
    daily_rate = sale.units_sold / observed_days
    reserve_horizon = _working_days_through_freight_cycles(
        start=_analysis_reference_date(batch),
        working_days=origin.working_days,
        shipment_weekdays=_shipment_weekdays(get_rule_map(db)),
        cycles=1,
    )
    expected = daily_rate * reserve_horizon
    if (
        daily_rate < rules.low_demand_daily_threshold
        and expected <= rules.reserve_low_expected_units_threshold
    ):
        return rules.low_demand_branch_reserve
    return rules.medium_high_demand_branch_reserve


def _sync_edited_need(
    db: Session,
    batch: ExcelBatchV2,
    recommendation: RecommendationV2,
) -> None:
    _sync_need_snapshot(
        db,
        batch,
        (
            recommendation.destination_branch,
            recommendation.sku,
            recommendation.size,
        ),
    )


def _sync_need_snapshot(
    db: Session,
    batch: ExcelBatchV2,
    need_key: tuple[str, str, str],
) -> None:
    destination, sku, size = need_key
    related = (
        db.query(RecommendationV2)
        .filter(
            RecommendationV2.run_id == batch.run_id,
            RecommendationV2.destination_branch == destination,
            RecommendationV2.sku == sku,
            RecommendationV2.size == size,
        )
        .all()
    )
    allocated = sum(row.recommended_quantity for row in related)
    snapshot = dict(batch.analysis_snapshot or {})
    details = [dict(item) for item in snapshot.get("details", [])]
    matched = next(
        (
            item
            for item in details
            if (
                item.get("branch"),
                item.get("sku"),
                item.get("size"),
            )
            == need_key
        ),
        None,
    )
    if matched is None:
        raise RuntimeError("No se encontró el detalle analítico del movimiento")
    needed = int(matched.get("needed_quantity") or 0)
    allocated = min(allocated, needed)
    residual = max(needed - allocated, 0)
    fulfillment = (
        "COMPLETE"
        if needed > 0 and allocated >= needed
        else "PARTIAL"
        if allocated > 0
        else "UNFILLED"
    )
    matched["allocated_quantity"] = allocated
    matched["residual_quantity"] = residual
    matched["fulfillment_status"] = fulfillment
    for row in related:
        row.fulfillment_status = fulfillment
    metrics = dict(snapshot.get("metrics", {}))
    metrics.update(
        {
            "unidades_asignadas": sum(
                int(item.get("allocated_quantity") or 0) for item in details
            ),
            "unidades_sin_resolver": sum(
                int(item.get("residual_quantity") or 0) for item in details
            ),
            "movimientos_f8": (
                db.query(RecommendationV2)
                .filter(RecommendationV2.run_id == batch.run_id)
                .count()
            ),
            "productos_completos": sum(
                item.get("fulfillment_status") == "COMPLETE" for item in details
            ),
            "productos_parciales": sum(
                item.get("fulfillment_status") == "PARTIAL" for item in details
            ),
            "productos_sin_stock_donante": sum(
                item.get("fulfillment_status") == "UNFILLED" for item in details
            ),
        }
    )
    batch.analysis_snapshot = {
        **snapshot,
        "details": details,
        "metrics": metrics,
    }


def build_result_workbook(db: Session, batch: ExcelBatchV2) -> bytes:
    if batch.status != "COMPLETED" or batch.run_id is None:
        raise RuntimeError("El lote todavía no tiene un F8 final")
    recommendations = (
        db.query(RecommendationV2)
        .filter(RecommendationV2.run_id == batch.run_id)
        .order_by(
            RecommendationV2.destination_branch.asc(),
            RecommendationV2.sku.asc(),
            RecommendationV2.size.asc(),
        )
        .all()
    )
    branches = {
        branch.code: branch
        for branch in db.query(BranchV2).all()
    }
    metadata = _metadata_by_variant(db, batch)
    recommendations.sort(
        key=lambda item: (
            item.destination_branch,
            item.sku,
            size_sort_key(
                item.size,
                category=metadata.get(
                    (item.sku, item.size),
                    {},
                ).get("category"),
                gender=metadata.get(
                    (item.sku, item.size),
                    {},
                ).get("gender"),
                size_system=metadata.get(
                    (item.sku, item.size),
                    {},
                ).get("size_system"),
            ),
            item.origin_branch,
        )
    )

    workbook = Workbook()
    f8 = workbook.active
    f8.title = "F8"
    f8_headers = [
        "ORIGEN",
        "MARCA",
        "CODIGO",
        "ARTICULO",
        "DESCRIPCION",
        "DESTINO",
        "TALLE",
        "CANTIDAD",
        "CATEGORIA",
        "GENERO",
        "SISTEMA_TALLE",
        "DISCIPLINA",
        "GRUPO_1",
        "GRUPO_2",
    ]
    f8.append(f8_headers)
    for item in recommendations:
        product = metadata.get((item.sku, item.size), {})
        f8.append(
            [
                _branch_name(branches, item.origin_branch),
                product.get("brand") or "",
                item.sku,
                item.sku,
                product.get("description") or "",
                _branch_name(branches, item.destination_branch),
                item.size,
                item.recommended_quantity,
                product.get("category") or "",
                product.get("gender") or "",
                product.get("size_system") or "",
                product.get("discipline") or "",
                product.get("group_1") or "",
                product.get("group_2") or "",
            ]
        )

    curve = workbook.create_sheet("CURVA_TALLES")
    curve_sizes = sorted(
        {item.size for item in recommendations},
        key=size_sort_key,
    )
    curve.append(
        [
            "ORIGEN",
            "MARCA",
            "CODIGO",
            "ARTICULO",
            "DESCRIPCION",
            "DESTINO",
            "CATEGORIA",
            "GENERO",
            "SISTEMA_TALLE",
            "DISCIPLINA",
            "GRUPO_1",
            "GRUPO_2",
            *curve_sizes,
            "TOTAL",
        ]
    )
    grouped_recommendations: dict[tuple[str, str, str], dict] = {}
    for item in recommendations:
        key = (
            item.origin_branch,
            item.destination_branch,
            item.sku,
        )
        group = grouped_recommendations.setdefault(
            key,
            {
                "product": metadata.get((item.sku, item.size), {}),
                "sizes": defaultdict(int),
            },
        )
        group["sizes"][item.size] += item.recommended_quantity
    for (origin, destination, sku), group in grouped_recommendations.items():
        product = group["product"]
        quantities = [
            group["sizes"].get(size, 0)
            for size in curve_sizes
        ]
        curve.append(
            [
                _branch_name(branches, origin),
                product.get("brand") or "",
                sku,
                sku,
                product.get("description") or "",
                _branch_name(branches, destination),
                product.get("category") or "",
                product.get("gender") or "",
                product.get("size_system") or "",
                product.get("discipline") or "",
                product.get("group_1") or "",
                product.get("group_2") or "",
                *quantities,
                sum(quantities),
            ]
        )

    analysis = workbook.create_sheet("ANALISIS")
    analysis_headers = [
        "SUCURSAL",
        "SKU",
        "TALLE",
        "STOCK_ACTUAL",
        "STOCK_OBJETIVO",
        "NECESIDAD",
        "ASIGNADO",
        "FALTANTE",
        "ESTADO",
        "DEMANDA_DIARIA",
        "PESO_SUCURSAL",
        "GRUPO_1",
        "GRUPO_2",
        "TIPO_PRODUCTO",
        "MARCA",
        "CATEGORIA",
        "GENERO",
        "SISTEMA_TALLE",
        "DISCIPLINA",
    ]
    analysis.append(analysis_headers)
    for item in (batch.analysis_snapshot or {}).get("details", []):
        analysis.append(
            [
                _branch_name(branches, item["branch"]),
                item["sku"],
                item["size"],
                item["current_stock"],
                item["target_stock"],
                item["needed_quantity"],
                item["allocated_quantity"],
                item["residual_quantity"],
                item["fulfillment_status"],
                item["daily_demand_rate"],
                item["demand_weight"],
                item.get("group_1") or "",
                item.get("group_2") or "",
                item.get("product_segment") or "",
                item.get("brand") or "",
                item.get("category") or "",
                item.get("gender") or "",
                item.get("size_system") or "",
                item.get("discipline") or "",
            ]
        )

    logistics = workbook.create_sheet("LOGISTICA")
    logistics.append(
        [
            "ORIGEN",
            "DESTINO",
            "SKU",
            "TALLE",
            "CANTIDAD",
            "RETIRO_ESTIMADO",
            "ENTREGA_ESTIMADA",
            "RUTA",
        ]
    )
    today = date.today()
    shipment_weekdays = _shipment_weekdays(get_rule_map(db))
    for item in recommendations:
        origin = branches.get(item.origin_branch)
        if origin and origin.is_depot:
            pickup = None
            delivery = _next_freight_day(today, shipment_weekdays)
            route = "DEPÓSITO → DESTINO"
        else:
            pickup = _next_freight_day(today, shipment_weekdays)
            delivery = _next_freight_day(pickup, shipment_weekdays)
            route = "ORIGEN → DEPÓSITO → DESTINO"
        logistics.append(
            [
                _branch_name(branches, item.origin_branch),
                _branch_name(branches, item.destination_branch),
                item.sku,
                item.size,
                item.recommended_quantity,
                pickup,
                delivery,
                route,
            ]
        )

    summary = workbook.create_sheet("RESUMEN")
    summary.append(["INDICADOR", "VALOR"])
    for key, value in (batch.analysis_snapshot or {}).get("metrics", {}).items():
        summary.append([key, value])
    period_from_row = summary.max_row + 1
    summary.append(["PERIODO_DESDE", batch.period_from])
    period_to_row = summary.max_row + 1
    summary.append(["PERIODO_HASTA", batch.period_to])
    stock_snapshot_row = summary.max_row + 1
    summary.append(
        ["FECHA_CORTE_STOCK", _excel_datetime(batch.stock_snapshot_at)]
    )
    summary.append(["VERSION_ALGORITMO", ALGORITHM_VERSION])

    for sheet in workbook.worksheets:
        _style_sheet(sheet)
    for cell in logistics["F"][1:] + logistics["G"][1:]:
        cell.number_format = "yyyy-mm-dd"
    summary.cell(period_from_row, 2).number_format = "yyyy-mm-dd"
    summary.cell(period_to_row, 2).number_format = "yyyy-mm-dd"
    summary.cell(stock_snapshot_row, 2).number_format = (
        "yyyy-mm-dd hh:mm"
    )

    output = io.BytesIO()
    workbook.save(output)
    return output.getvalue()


def _excel_datetime(value: datetime | None) -> datetime | None:
    """Excel solo admite datetimes sin zona horaria.

    PostgreSQL conserva `tzinfo`, mientras SQLite suele descartarlo. Por eso
    este error solo aparecía en producción al exportar el F8.
    """
    if value is None or value.tzinfo is None:
        return value
    return value.astimezone(timezone.utc).replace(tzinfo=None)


def _read_sales_rows(
    db: Session,
    *,
    filename: str,
    content: bytes,
    selected_branch: BranchV2 | None,
    centralized: bool,
    enforce_period: bool,
    period_from: date,
    period_to: date,
) -> tuple[list[dict], str, list[dict]]:
    headers, rows, file_hash = _read_workbook(filename, content)
    fields = _map_headers(headers)
    missing = [
        name
        for name in ("sku", "size")
        if fields.get(name) is None
    ]
    daily_columns = [
        index
        for index, header in enumerate(headers)
        if re.fullmatch(
            r"(?:DIA_?)?[1-7]",
            header,
        )
    ]
    if fields.get("units_sold") is None and not daily_columns:
        missing.append("units_sold")
    if centralized and fields.get("branch") is None:
        missing.append("branch")
    if enforce_period:
        if fields.get("period_from") is None:
            missing.append("period_from")
        if fields.get("period_to") is None:
            missing.append("period_to")
    if missing:
        raise WorkbookInputError(
            "Faltan columnas obligatorias en el archivo de ventas",
            [
                {
                    "field": name,
                    "message": f"Columna faltante: {name}",
                }
                for name in missing
            ],
        )

    errors: list[dict] = []
    returned_units = 0
    return_rows = 0
    zero_quantity_rows = 0
    zero_quantity_nonzero_amount_rows = 0
    amount_sign_mismatch_rows = 0
    aggregated: dict[tuple[int, str, str], dict] = {}
    for row_number, values in rows:
        if _row_is_empty(values):
            continue
        try:
            raw_branch = _value(values, fields.get("branch"))
            branch = selected_branch or _resolve_branch(db, raw_branch)
            if branch is None:
                raise ValueError(f"Sucursal desconocida: {raw_branch}")
            if (
                selected_branch is not None
                and raw_branch not in (None, "")
                and _resolve_branch(db, raw_branch).id != selected_branch.id
            ):
                raise ValueError(
                    "La sucursal de la fila no coincide con la carga"
                )
            if enforce_period:
                row_period_from = _as_date(
                    _value(values, fields.get("period_from")),
                    "PERIODO_DESDE",
                )
                row_period_to = _as_date(
                    _value(values, fields.get("period_to")),
                    "PERIODO_HASTA",
                )
                if (
                    row_period_from != period_from
                    or row_period_to != period_to
                ):
                    raise ValueError(
                        "El período del archivo no coincide con el solicitado "
                        f"({period_from:%d/%m/%Y} al {period_to:%d/%m/%Y})"
                    )
            sku, source_item_id = _sku_and_item_id(values, fields)
            brand = _optional_text(_value(values, fields.get("brand")))
            category = _optional_text(_value(values, fields.get("category")))
            gender = _optional_text(_value(values, fields.get("gender")))
            size = normalize_size(
                _value(values, fields["size"]),
                category=category,
                gender=gender,
            )
            if not size:
                raise ValueError("Talle vacío")
            size_system = normalize_size_system(
                _value(values, fields.get("size_system")),
                brand=brand,
                category=category,
                size=size,
            )
            if fields.get("units_sold") is not None:
                units = _integer(
                    _value(values, fields["units_sold"]),
                    "CANT_VENDIDA",
                )
            else:
                units = sum(
                    _integer(
                        _value(values, index) or 0,
                        headers[index],
                    )
                    for index in daily_columns
                )
            if units < 0:
                return_rows += 1
                returned_units += abs(units)
            raw_amount = _value(values, fields.get("sales_amount"))
            amount = (
                _number(raw_amount, "IMPORTE")
                if raw_amount not in (None, "")
                else None
            )
            if units == 0:
                zero_quantity_rows += 1
                if amount not in (None, 0):
                    zero_quantity_nonzero_amount_rows += 1
            elif amount not in (None, 0) and (
                (units < 0) != (amount < 0)
            ):
                amount_sign_mismatch_rows += 1
            days_with_stock = _optional_positive_int(
                _value(values, fields.get("days_with_stock")),
                "DIAS_CON_STOCK",
            )
            key = (branch.id, sku, size)
            if key not in aggregated:
                aggregated[key] = {
                    "branch": branch,
                    "source_item_id": source_item_id,
                    "sku": sku,
                    "size": size,
                    "size_system": size_system,
                    "units_sold": 0,
                    "gross_units_sold": 0,
                    "returned_units": 0,
                    "net_sales_amount": None,
                    "days_with_stock": days_with_stock,
                    "brand": brand,
                    "category": category,
                    "discipline": _optional_text(
                        _value(values, fields.get("discipline"))
                    ),
                    "gender": gender,
                    "group_1": _optional_text(
                        _value(values, fields.get("group_1"))
                    ),
                    "group_2": _optional_text(
                        _value(values, fields.get("group_2"))
                    ),
                    "group_3": _optional_text(
                        _value(values, fields.get("group_3"))
                    ),
                    "price_list": _optional_text(
                        _value(values, fields.get("price_list"))
                    ),
                    "retail_price": _optional_number(
                        _value(values, fields.get("retail_price")),
                        "PVP",
                    ),
                    "days_since_last_sale": _days_since_last_sale(
                        _value(values, fields.get("days_since_last_sale"))
                    ),
                    "description": _optional_text(
                        _value(values, fields.get("description"))
                    ),
                    "source_row": row_number,
                }
            elif aggregated[key]["size_system"] != size_system:
                raise ValueError(
                    "Una misma variante tiene sistemas de talle distintos"
                )
            aggregated[key]["units_sold"] += units
            aggregated[key]["gross_units_sold"] += max(units, 0)
            aggregated[key]["returned_units"] += max(-units, 0)
            if amount is not None:
                current_amount = aggregated[key]["net_sales_amount"] or 0
                aggregated[key]["net_sales_amount"] = current_amount + amount
            if days_with_stock:
                current = aggregated[key]["days_with_stock"] or 0
                aggregated[key]["days_with_stock"] = max(
                    current,
                    days_with_stock,
                )
        except (AttributeError, TypeError, ValueError) as error:
            if len(errors) < 50:
                errors.append(
                    {"row": row_number, "message": str(error)}
                )
    if errors:
        raise WorkbookInputError(
            "El archivo de ventas contiene filas inválidas",
            errors,
        )
    if not aggregated:
        raise WorkbookInputError("El archivo de ventas no contiene datos")
    negative_variants = 0
    for row in aggregated.values():
        if row["units_sold"] < 0:
            negative_variants += 1
            row["units_sold"] = 0
    warnings: list[dict] = []
    if return_rows:
        warnings.append(
            {
                "severity": "WARNING",
                "code": "RETURNS_NETTED",
                "message": (
                    f"Se descontaron {returned_units} unidades devueltas "
                    f"en {return_rows} filas. Las variantes con saldo "
                    "negativo se tomaron como demanda cero."
                ),
                "return_rows": return_rows,
                "returned_units": returned_units,
                "negative_variants_clamped": negative_variants,
            }
        )
    if zero_quantity_rows:
        warnings.append(
            {
                "severity": "WARNING",
                "code": "ZERO_QUANTITY_ROWS",
                "message": (
                    f"Se encontraron {zero_quantity_rows} filas con cantidad "
                    "cero; no generan demanda. "
                    f"{zero_quantity_nonzero_amount_rows} tienen un importe "
                    "distinto de cero y se consideran ajustes comerciales."
                ),
                "zero_quantity_rows": zero_quantity_rows,
                "nonzero_amount_rows": zero_quantity_nonzero_amount_rows,
            }
        )
    if amount_sign_mismatch_rows:
        warnings.append(
            {
                "severity": "WARNING",
                "code": "AMOUNT_SIGN_MISMATCH",
                "message": (
                    f"Hay {amount_sign_mismatch_rows} filas donde cantidad e "
                    "importe tienen signos opuestos. Revisalas antes de "
                    "distribuir el F8."
                ),
                "rows": amount_sign_mismatch_rows,
            }
        )
    return list(aggregated.values()), file_hash, warnings


def _read_stock_rows(
    db: Session,
    *,
    filename: str,
    content: bytes,
) -> tuple[list[dict], str, datetime | None]:
    headers, rows, file_hash = _read_workbook(filename, content)
    fields = _map_headers(headers)
    if fields.get("branch") is None:
        wide_columns = _wide_branch_columns(db, headers, fields)
        if wide_columns and fields.get("sku") is not None and fields.get("size") is not None:
            return _read_wide_stock_rows(
                headers=headers,
                rows=rows,
                fields=fields,
                file_hash=file_hash,
                branch_columns=wide_columns,
            )
    missing = [
        name
        for name in ("branch", "sku", "size", "physical_stock")
        if fields.get(name) is None
    ]
    if missing:
        raise WorkbookInputError(
            "Faltan columnas obligatorias en el archivo de stock",
            [
                {
                    "field": name,
                    "message": f"Columna faltante: {name}",
                }
                for name in missing
            ],
        )

    errors: list[dict] = []
    aggregated: dict[tuple[int, str, str], dict] = {}
    snapshot_at: datetime | None = None
    for row_number, values in rows:
        if _row_is_empty(values):
            continue
        try:
            branch = _resolve_branch(
                db,
                _value(values, fields["branch"]),
            )
            sku, source_item_id = _sku_and_item_id(values, fields)
            brand = _optional_text(_value(values, fields.get("brand")))
            category = _optional_text(_value(values, fields.get("category")))
            gender = _optional_text(_value(values, fields.get("gender")))
            size = normalize_size(
                _value(values, fields["size"]),
                category=category,
                gender=gender,
            )
            if not size:
                raise ValueError("Talle vacío")
            size_system = normalize_size_system(
                _value(values, fields.get("size_system")),
                brand=brand,
                category=category,
                size=size,
            )
            values_by_stock = {
                name: _non_negative_int(
                    _value(values, fields.get(name)) or 0,
                    name,
                )
                for name in (
                    "physical_stock",
                    "reserved_stock",
                    "inbound_stock",
                    "outbound_stock",
                )
            }
            key = (branch.id, sku, size)
            if key not in aggregated:
                aggregated[key] = {
                    "branch": branch,
                    "source_item_id": source_item_id,
                    "sku": sku,
                    "size": size,
                    "size_system": size_system,
                    **{
                        stock_name: 0
                        for stock_name in values_by_stock
                    },
                    "brand": brand,
                    "category": category,
                    "discipline": _optional_text(
                        _value(values, fields.get("discipline"))
                    ),
                    "gender": gender,
                    "group_1": _optional_text(
                        _value(values, fields.get("group_1"))
                    ),
                    "group_2": _optional_text(
                        _value(values, fields.get("group_2"))
                    ),
                    "group_3": _optional_text(
                        _value(values, fields.get("group_3"))
                    ),
                    "price_list": _optional_text(
                        _value(values, fields.get("price_list"))
                    ),
                    "retail_price": _optional_number(
                        _value(values, fields.get("retail_price")),
                        "PVP",
                    ),
                    "days_since_last_sale": _days_since_last_sale(
                        _value(values, fields.get("days_since_last_sale"))
                    ),
                    "description": _optional_text(
                        _value(values, fields.get("description"))
                    ),
                    "source_row": row_number,
                }
            elif aggregated[key]["size_system"] != size_system:
                raise ValueError(
                    "Una misma variante tiene sistemas de talle distintos"
                )
            for stock_name, stock_value in values_by_stock.items():
                aggregated[key][stock_name] += stock_value
            raw_snapshot = _value(values, fields.get("snapshot_at"))
            parsed_snapshot = _as_datetime(raw_snapshot)
            if parsed_snapshot is not None:
                if snapshot_at is not None and parsed_snapshot != snapshot_at:
                    raise ValueError(
                        "FECHA_CORTE debe ser igual en todas las filas"
                    )
                snapshot_at = parsed_snapshot
        except (AttributeError, TypeError, ValueError) as error:
            if len(errors) < 50:
                errors.append(
                    {"row": row_number, "message": str(error)}
                )
    if errors:
        raise WorkbookInputError(
            "El archivo de stock contiene filas inválidas",
            errors,
        )
    if not aggregated:
        raise WorkbookInputError("El archivo de stock no contiene datos")
    return list(aggregated.values()), file_hash, snapshot_at


def _wide_branch_columns(
    db: Session,
    headers: list[str],
    fields: dict[str, int | None],
) -> list[tuple[int, BranchV2]]:
    mapped = {index for index in fields.values() if index is not None}
    result = []
    for index, header in enumerate(headers):
        if index in mapped or not header:
            continue
        try:
            result.append((index, _resolve_branch(db, header)))
        except ValueError:
            continue
    return result


def _read_wide_stock_rows(
    *,
    headers: list[str],
    rows: list[tuple[int, tuple]],
    fields: dict[str, int | None],
    file_hash: str,
    branch_columns: list[tuple[int, BranchV2]],
) -> tuple[list[dict], str, datetime | None]:
    result: list[dict] = []
    errors: list[dict] = []
    snapshot_at: datetime | None = None
    for row_number, values in rows:
        if _row_is_empty(values):
            continue
        try:
            sku, source_item_id = _sku_and_item_id(values, fields)
            brand = _optional_text(_value(values, fields.get("brand")))
            category = _optional_text(_value(values, fields.get("category")))
            gender = _optional_text(_value(values, fields.get("gender")))
            size = normalize_size(
                _value(values, fields["size"]),
                category=category,
                gender=gender,
            )
            if not size:
                raise ValueError("Talle vacÃ­o")
            size_system = normalize_size_system(
                _value(values, fields.get("size_system")),
                brand=brand,
                category=category,
                size=size,
            )
            common = {
                "source_item_id": source_item_id,
                "sku": sku,
                "size": size,
                "size_system": size_system,
                "reserved_stock": 0,
                "inbound_stock": 0,
                "outbound_stock": 0,
                "brand": brand,
                "category": category,
                "discipline": _optional_text(_value(values, fields.get("discipline"))),
                "gender": gender,
                "group_1": _optional_text(_value(values, fields.get("group_1"))),
                "group_2": _optional_text(_value(values, fields.get("group_2"))),
                "group_3": _optional_text(_value(values, fields.get("group_3"))),
                "price_list": _optional_text(_value(values, fields.get("price_list"))),
                "retail_price": _optional_number(_value(values, fields.get("retail_price")), "PVP"),
                "days_since_last_sale": _days_since_last_sale(_value(values, fields.get("days_since_last_sale"))),
                "description": _optional_text(_value(values, fields.get("description"))),
                "source_row": row_number,
            }
            for index, branch in branch_columns:
                raw_stock = _value(values, index)
                if raw_stock in (None, ""):
                    continue
                physical_stock = _non_negative_int(raw_stock, headers[index])
                if physical_stock == 0:
                    continue
                result.append({"branch": branch, "physical_stock": physical_stock, **common})
            parsed_snapshot = _as_datetime(_value(values, fields.get("snapshot_at")))
            if parsed_snapshot is not None:
                if snapshot_at is not None and parsed_snapshot != snapshot_at:
                    raise ValueError("FECHA_CORTE debe ser igual en todas las filas")
                snapshot_at = parsed_snapshot
        except (AttributeError, TypeError, ValueError) as error:
            if len(errors) < 50:
                errors.append({"row": row_number, "message": str(error)})
    if errors:
        raise WorkbookInputError("El stock matricial contiene filas invÃ¡lidas", errors)
    if not result:
        raise WorkbookInputError("El archivo de stock no contiene posiciones positivas")
    return result, file_hash, snapshot_at


def _read_catalog_rows(
    *,
    filename: str,
    content: bytes,
) -> tuple[list[dict], str, datetime | None]:
    headers, rows, file_hash = _read_workbook(filename, content)
    fields = _map_headers(headers)
    missing = [
        field
        for field in ("sku", "physical_stock")
        if fields.get(field) is None
    ]
    if missing:
        raise WorkbookInputError(
            "Faltan columnas obligatorias en el maestro de productos",
            [{"field": field, "message": f"Columna faltante: {field}"}
             for field in missing],
        )
    errors: list[dict] = []
    aggregated: dict[str, dict] = {}
    for row_number, values in rows:
        if _row_is_empty(values):
            continue
        try:
            sku, source_item_id = _sku_and_item_id(values, fields)
            stock = _non_negative_int(
                _value(values, fields["physical_stock"]) or 0,
                "STOCK",
            )
            metadata = {
                "source_item_id": source_item_id,
                "sku": sku,
                "category": _optional_text(
                    _value(values, fields.get("category"))
                ),
                "gender": _optional_text(
                    _value(values, fields.get("gender"))
                ),
                "discipline": _optional_text(
                    _value(values, fields.get("discipline"))
                ),
                "group_1": _optional_text(
                    _value(values, fields.get("group_1"))
                ),
                "group_2": _optional_text(
                    _value(values, fields.get("group_2"))
                ),
                "group_3": _optional_text(
                    _value(values, fields.get("group_3"))
                ),
                "price_list": _optional_text(
                    _value(values, fields.get("price_list"))
                ),
                "retail_price": _optional_number(
                    _value(values, fields.get("retail_price")),
                    "PVP",
                ),
                "days_since_last_sale": _days_since_last_sale(
                    _value(values, fields.get("days_since_last_sale"))
                ),
                "brand": _optional_text(
                    _value(values, fields.get("brand"))
                ),
                "description": _optional_text(
                    _value(values, fields.get("description"))
                ),
                "total_stock": stock,
                "source_row": row_number,
            }
            previous = aggregated.get(sku)
            if previous is None:
                aggregated[sku] = metadata
            else:
                previous["total_stock"] += stock
                for key, value in metadata.items():
                    if key not in {"total_stock", "source_row", "sku"}:
                        previous[key] = previous[key] or value
        except (AttributeError, TypeError, ValueError) as error:
            if len(errors) < 50:
                errors.append({"row": row_number, "message": str(error)})
    if errors:
        raise WorkbookInputError(
            "El maestro de productos contiene filas invÃ¡lidas",
            errors,
        )
    if not aggregated:
        raise WorkbookInputError("El maestro no contiene productos")
    return list(aggregated.values()), file_hash, _snapshot_from_filename(filename)


def _calculate_analysis(db: Session, batch: ExcelBatchV2):
    sales = (
        db.query(ExcelSaleRowV2)
        .filter(ExcelSaleRowV2.batch_id == batch.id)
        .all()
    )
    stock = (
        db.query(ExcelStockRowV2)
        .filter(ExcelStockRowV2.batch_id == batch.id)
        .all()
    )
    catalog_by_sku = {
        row.sku: row
        for row in db.query(ExcelCatalogRowV2)
        .filter(ExcelCatalogRowV2.batch_id == batch.id)
        .all()
    }
    if not sales or not stock:
        raise RuntimeError("Faltan ventas o stock para analizar")

    branches = {
        branch.id: branch
        for branch in db.query(BranchV2).all()
    }
    historical_rates = _historical_demand_rates(db, batch, branches)
    current_sale_keys = {
        (row.branch_id, row.sku, row.size)
        for row in sales
    }
    active_product_keys = {
        (row.branch_id, row.sku)
        for row in sales
        if row.units_sold > 0
    }
    demand_rows = list(sales)
    for stock_row in stock:
        key = (stock_row.branch_id, stock_row.sku, stock_row.size)
        if (
            key not in current_sale_keys
            and (stock_row.branch_id, stock_row.sku) in active_product_keys
            and historical_rates.get(key, 0) > 0
        ):
            demand_rows.append(
                SimpleNamespace(
                    branch_id=stock_row.branch_id,
                    sku=stock_row.sku,
                    size=stock_row.size,
                    size_system=stock_row.size_system,
                    units_sold=0,
                    days_with_stock=None,
                    brand=stock_row.brand,
                    category=stock_row.category,
                    discipline=stock_row.discipline,
                    gender=stock_row.gender,
                    group_1=stock_row.group_1,
                    group_2=stock_row.group_2,
                    description=stock_row.description,
                    synthetic_history=True,
                )
            )
    stock_by_key = {
        (row.branch_id, row.sku, row.size): row
        for row in stock
    }
    stock_by_branch_sku: dict[
        tuple[int, str],
        list[ExcelStockRowV2],
    ] = defaultdict(list)
    for row in stock:
        stock_by_branch_sku[(row.branch_id, row.sku)].append(row)
    rule_map = get_rule_map(db)
    shipment_weekdays = _shipment_weekdays(rule_map)
    coverage_cycles = max(int(rule_map.get("coverage_freight_cycles", 3)), 1)
    reference_date = _analysis_reference_date(batch)
    outgoing_commitments, incoming_commitments = _active_commitments(db)
    rates: dict[tuple[int, str, str], float] = {}
    needs: list[DemandNeed] = []
    need_meta: dict[tuple[str, str, str], dict] = {}
    blocked_needs: list[dict] = []
    blocked_details: list[dict] = []
    for row in demand_rows:
        branch = branches[row.branch_id]
        if not branch.is_selling:
            continue
        observed_days = row.days_with_stock or _operating_days(
            batch.period_from,
            batch.period_to,
            branch.working_days,
        )
        observed_days = max(observed_days, 1)
        current_rate = (row.units_sold / observed_days) * branch.demand_weight
        historical_rate = historical_rates.get(
            (row.branch_id, row.sku, row.size),
            0,
        ) * branch.demand_weight
        if getattr(row, "synthetic_history", False):
            rate = historical_rate
            demand_source = "HISTORICAL_SIZE_CURVE"
        elif historical_rate > 0:
            rate = current_rate * 0.65 + historical_rate * 0.35
            demand_source = "CURRENT_AND_HISTORY"
        else:
            rate = current_rate
            demand_source = "CURRENT"
        rates[(row.branch_id, row.sku, row.size)] = rate
        stock_row = stock_by_key.get((row.branch_id, row.sku, row.size))
        variant_key = (row.branch_id, row.sku, row.size)
        current = (
            _operational_destination_stock(stock_row)
            + incoming_commitments.get(variant_key, 0)
        )
        target_days = _working_days_through_freight_cycles(
            start=reference_date,
            working_days=branch.working_days,
            shipment_weekdays=shipment_weekdays,
            cycles=coverage_cycles,
        )
        target = max(math.ceil(rate * target_days), 1) if rate > 0 else 0
        needed = max(target - current, 0)
        if needed <= 0:
            continue
        product_segment, group_1, group_2 = _classify_product_segment(
            branch=branch,
            sale_row=row,
            stock_rows=stock_by_branch_sku.get(
                (row.branch_id, row.sku),
                [],
            ),
            catalog_row=catalog_by_sku.get(row.sku),
        )
        catalog_row = catalog_by_sku.get(row.sku)
        base_meta = {
            "current_stock": current,
            "target_stock": target,
            "daily_demand_rate": round(rate, 6),
            "demand_weight": branch.demand_weight,
            "coverage_working_days": target_days,
            "incoming_committed": incoming_commitments.get(variant_key, 0),
            "demand_source": demand_source,
            "current_daily_rate": round(current_rate, 6),
            "historical_daily_rate": round(historical_rate, 6),
            "brand": row.brand or getattr(catalog_row, "brand", None),
            "category": row.category or getattr(catalog_row, "category", None),
            "discipline": row.discipline or getattr(catalog_row, "discipline", None),
            "gender": row.gender or getattr(catalog_row, "gender", None),
            "size_system": row.size_system,
            "group_1": group_1,
            "group_2": group_2,
            "product_segment": product_segment,
        }
        if product_segment == "OUTLET" and not branch.is_outlet:
            blocked_need = {
                "branch": branch.code,
                "sku": row.sku,
                "size": row.size,
                "needed_quantity": needed,
                "allocated_quantity": 0,
                "residual_quantity": needed,
                "fulfillment_status": "BLOCKED_OUTLET_POLICY",
            }
            blocked_needs.append(blocked_need)
            blocked_details.append(
                {
                    **blocked_need,
                    **base_meta,
                }
            )
            continue
        stockout_bonus = 50 if current == 0 else 0
        shortage_ratio = needed / max(target, 1)
        priority = round(
            rate * 100 + stockout_bonus + shortage_ratio * 25,
            4,
        )
        need = DemandNeed(
            branch=branch.code,
            sku=row.sku,
            size=row.size,
            current_stock=current,
            target_stock=target,
            daily_demand_rate=rate,
            priority_score=priority,
        )
        needs.append(need)
        need_meta[(branch.code, row.sku, row.size)] = {
            **base_meta,
        }

    supplies = [
        SupplyPosition(
            branch=branches[row.branch_id].code,
            sku=row.sku,
            size=row.size,
            physical_stock=row.physical_stock,
            reserved_stock=row.reserved_stock,
            outbound_stock=(
                row.outbound_stock
                + outgoing_commitments.get(
                    (row.branch_id, row.sku, row.size),
                    0,
                )
            ),
            daily_demand_rate=rates.get(
                (row.branch_id, row.sku, row.size),
                0,
            ),
            is_depot=branches[row.branch_id].is_depot,
            reserve_horizon_days=_working_days_through_freight_cycles(
                start=reference_date,
                working_days=branches[row.branch_id].working_days,
                shipment_weekdays=shipment_weekdays,
                cycles=1,
            ),
        )
        for row in stock
        if row.physical_stock > 0
    ]
    recent = _recent_transfers(db, branches)
    result = optimize_replenishment(
        needs=needs,
        supplies=supplies,
        rules=get_allocation_rules(db),
        recent_transfers=recent,
    )
    result_by_key = {
        (item.branch, item.sku, item.size): item
        for item in result.needs
    }
    details = []
    for need in needs:
        key = (need.branch, need.sku, need.size)
        need_result = result_by_key[key]
        details.append(
            {
                "branch": need.branch,
                "sku": need.sku,
                "size": need.size,
                **need_meta[key],
                "needed_quantity": need_result.needed_quantity,
                "allocated_quantity": need_result.allocated_quantity,
                "residual_quantity": need_result.residual_quantity,
                "fulfillment_status": need_result.fulfillment_status,
            }
        )
    details.extend(blocked_details)
    blocked_units = sum(
        item["needed_quantity"]
        for item in blocked_needs
    )
    metrics = {
        "sucursales_con_ventas": len({row.branch_id for row in sales}),
        "variantes_vendidas": len(sales),
        "variantes_stock": len(stock),
        "necesidades_detectadas": len(result.needs) + len(blocked_needs),
        "unidades_necesarias": sum(
            item.needed_quantity
            for item in result.needs
        ) + blocked_units,
        "unidades_asignadas": sum(
            item.allocated_quantity
            for item in result.needs
        ),
        "unidades_sin_resolver": sum(
            item.residual_quantity
            for item in result.needs
        ) + blocked_units,
        "movimientos_f8": len(result.recommendations),
        "productos_completos": sum(
            item.fulfillment_status == "COMPLETE"
            for item in result.needs
        ),
        "productos_parciales": sum(
            item.fulfillment_status == "PARTIAL"
            for item in result.needs
        ),
        "productos_sin_stock_donante": sum(
            item.fulfillment_status == "UNFILLED"
            for item in result.needs
        ),
        "productos_bloqueados_politica_outlet": len(blocked_needs),
        "productos_outlet_candidatos": sum(
            item.get("product_segment") == "OUTLET_CANDIDATE"
            for item in details
        ),
    }
    return result, details, metrics, blocked_needs


def _classify_product_segment(
    *,
    branch: BranchV2,
    sale_row: ExcelSaleRowV2,
    stock_rows: list[ExcelStockRowV2],
    catalog_row: ExcelCatalogRowV2 | None = None,
) -> tuple[str, str | None, str | None]:
    group_1 = sale_row.group_1 or next(
        (row.group_1 for row in stock_rows if row.group_1),
        None,
    ) or getattr(catalog_row, "group_1", None)
    group_2 = sale_row.group_2 or next(
        (row.group_2 for row in stock_rows if row.group_2),
        None,
    ) or getattr(catalog_row, "group_2", None)
    explicit = _explicit_product_segment(
        group_1,
        group_2,
        sale_row.description or getattr(catalog_row, "description", None),
    )
    if explicit:
        return explicit, group_1, group_2
    if branch.is_outlet:
        total_stock = sum(row.physical_stock for row in stock_rows)
        segment = (
            "OUTLET_CANDIDATE"
            if total_stock <= 10
            else "LINE"
        )
        return segment, group_1, group_2
    return "LINE", group_1, group_2


def _explicit_product_segment(
    group_1: str | None,
    group_2: str | None,
    description: str | None = None,
) -> str | None:
    values = [
        value.strip()
        for value in (group_1, group_2)
        if value and value.strip()
    ]
    for value in values:
        normalized = _normalize_header(value)
        if value == "%%%" or "OUTLET" in normalized:
            return "OUTLET"
    for value in values:
        if "LINEA" in _normalize_header(value):
            return "LINE"
    if (
        description
        and description.strip().startswith("%%%")
    ):
        return "OUTLET"
    return None


def _read_workbook(filename: str, content: bytes):
    if not filename.lower().endswith(".xlsx"):
        raise WorkbookInputError("Solo se aceptan archivos .xlsx")
    if len(content) > MAX_FILE_BYTES:
        raise WorkbookInputError("El archivo supera el límite de 25 MB")
    if not content.startswith(b"PK"):
        raise WorkbookInputError("El archivo no es un .xlsx válido")
    try:
        workbook = load_workbook(
            io.BytesIO(content),
            read_only=True,
            data_only=True,
            keep_links=False,
        )
        sheet = workbook.active
        iterator = sheet.iter_rows(values_only=True)
        header_row_number = None
        raw_headers = None
        buffered_rows = []
        known_headers = set().union(*HEADER_ALIASES.values())
        for row_number, values in enumerate(iterator, start=1):
            normalized = [_normalize_header(value) for value in values]
            recognized = {
                header
                for header in normalized
                if header in known_headers
            }
            has_sku = bool(
                recognized.intersection(HEADER_ALIASES["sku"])
            )
            has_data_axis = any(
                recognized.intersection(HEADER_ALIASES[field])
                for field in ("size", "units_sold", "physical_stock")
            )
            if len(recognized) >= 2 and has_sku and has_data_axis:
                header_row_number = row_number
                raw_headers = values
                break
            if row_number >= 20:
                break
            buffered_rows.append(values)
        if raw_headers is None or header_row_number is None:
            if not buffered_rows:
                raise WorkbookInputError("El archivo está vacío")
            raise WorkbookInputError(
                "No se encontró una fila de encabezados válida"
            )
        headers = [_normalize_header(value) for value in raw_headers]
        non_empty_headers = [header for header in headers if header]
        if len(set(non_empty_headers)) != len(non_empty_headers):
            raise WorkbookInputError("Hay encabezados duplicados")
        rows = []
        for row_number, values in enumerate(
            iterator,
            start=header_row_number + 1,
        ):
            if row_number > header_row_number + MAX_ROWS:
                raise WorkbookInputError(
                    f"El archivo supera {MAX_ROWS} filas"
                )
            rows.append((row_number, values))
        workbook.close()
    except WorkbookInputError:
        raise
    except Exception as error:
        raise WorkbookInputError(
            "No se pudo leer el archivo Excel"
        ) from error
    return headers, rows, hashlib.sha256(content).hexdigest()


def _map_headers(headers: list[str]) -> dict[str, int | None]:
    return {
        field: next(
            (
                index
                for index, header in enumerate(headers)
                if header in aliases
            ),
            None,
        )
        for field, aliases in HEADER_ALIASES.items()
    }


def _resolve_branch(db: Session, value: object) -> BranchV2:
    code = resolve_branch_code(value)
    if code:
        branch = (
            db.query(BranchV2)
            .filter(BranchV2.code == code)
            .first()
        )
        if branch:
            return branch
    normalized = _normalize_header(value)
    for branch in db.query(BranchV2).all():
        if normalized in {
            _normalize_header(branch.code),
            _normalize_header(branch.name),
        }:
            return branch
    raise ValueError(f"Sucursal desconocida: {value}")


def _resolve_expected_codes(
    db: Session,
    values: list[str] | None,
) -> list[str]:
    if not values:
        return [
            branch.code
            for branch in db.query(BranchV2)
            .filter(
                BranchV2.active.is_(True),
                BranchV2.is_selling.is_(True),
            )
            .order_by(BranchV2.code.asc())
            .all()
        ]
    resolved = sorted({_resolve_branch(db, value).code for value in values})
    invalid = [
        code
        for code in resolved
        if not (
            db.query(BranchV2)
            .filter(
                BranchV2.code == code,
                BranchV2.active.is_(True),
                BranchV2.is_selling.is_(True),
            )
            .first()
        )
    ]
    if invalid:
        raise ValueError(
            f"No son sucursales de venta activas: {', '.join(invalid)}"
        )
    return resolved


def _sales_upload_branch(
    db: Session,
    *,
    actor: UserV2,
    batch: ExcelBatchV2,
    branch_code: str | None,
) -> BranchV2:
    if actor.role == UserRole.BRANCH_MANAGER.value:
        branch = db.get(BranchV2, actor.branch_id)
        if branch is None:
            raise PermissionError("El usuario no tiene sucursal asignada")
        if branch_code and _resolve_branch(db, branch_code).id != branch.id:
            raise PermissionError("Solo podés cargar ventas de tu sucursal")
    elif actor.role in MANAGER_ROLES:
        if not branch_code:
            raise ValueError(
                "Indicá branch_code para la carga distribuida"
            )
        branch = _resolve_branch(db, branch_code)
    else:
        raise PermissionError("No tenés permiso para cargar ventas")
    if branch.code not in (batch.expected_branch_codes or []):
        raise ValueError("La sucursal no forma parte de este lote")
    return branch


def _replace_upload(
    db: Session,
    *,
    batch: ExcelBatchV2,
    actor: UserV2,
    file_type: str,
    scope_key: str,
    branch: BranchV2 | None,
    filename: str,
    file_hash: str,
    row_count: int,
) -> ExcelUploadV2:
    upload = (
        db.query(ExcelUploadV2)
        .filter(
            ExcelUploadV2.batch_id == batch.id,
            ExcelUploadV2.scope_key == scope_key,
        )
        .first()
    )
    if upload is None:
        upload = ExcelUploadV2(
            batch_id=batch.id,
            file_type=file_type,
            scope_key=scope_key,
        )
        db.add(upload)
    upload.branch_id = branch.id if branch else None
    upload.original_filename = filename[:255]
    upload.sha256 = file_hash
    upload.row_count = row_count
    upload.status = "VALID"
    upload.errors = []
    upload.uploaded_by_id = actor.id
    upload.updated_at = datetime.now(timezone.utc)
    db.flush()
    return upload


def _refresh_batch_status(db: Session, batch: ExcelBatchV2) -> None:
    uploads = (
        db.query(ExcelUploadV2)
        .filter(
            ExcelUploadV2.batch_id == batch.id,
            ExcelUploadV2.status == "VALID",
        )
        .all()
    )
    has_stock = any(item.file_type == "STOCK" for item in uploads)
    if batch.mode == "CENTRALIZED":
        has_sales = any(
            item.scope_key == "SALES:ALL"
            for item in uploads
        )
        missing: list[str] = []
    else:
        branch_ids = {
            item.branch_id
            for item in uploads
            if item.file_type == "SALES" and item.branch_id is not None
        }
        codes = {
            branch.code
            for branch in db.query(BranchV2)
            .filter(BranchV2.id.in_(branch_ids or {-1}))
            .all()
        }
        missing = sorted(
            set(batch.expected_branch_codes or []) - codes
        )
        has_sales = not missing
    if has_stock and has_sales:
        batch.status = "READY"
        batch.error_summary = None
    else:
        batch.status = "DRAFT"
        parts = []
        if not has_stock:
            parts.append("falta el stock consolidado")
        if batch.mode == "CENTRALIZED" and not has_sales:
            parts.append("faltan las ventas consolidadas")
        elif missing:
            parts.append(
                "faltan ventas de: " + ", ".join(missing)
            )
        batch.error_summary = "; ".join(parts)


def _invalidate_analysis(batch: ExcelBatchV2) -> None:
    batch.run_id = None
    batch.completed_at = None
    batch.accepted_revision = None
    batch.accepted_at = None
    batch.accepted_by_id = None
    batch.distributed_at = None
    batch.distributed_by_id = None
    batch.analysis_snapshot = {}


def _recent_transfers(
    db: Session,
    branches: dict[int, BranchV2],
) -> list[RecentTransfer]:
    cutoff = datetime.now(timezone.utc) - timedelta(days=7)
    rows = (
        db.query(TransferV2)
        .filter(
            TransferV2.status == "COMPLETED",
            TransferV2.completed_at.is_not(None),
            TransferV2.completed_at >= cutoff,
        )
        .all()
    )
    today = date.today()
    result = []
    for row in rows:
        completed = row.completed_at
        completed_date = (
            completed.date()
            if isinstance(completed, datetime)
            else today
        )
        result.append(
            RecentTransfer(
                origin=branches[row.origin_branch_id].code,
                destination=branches[row.destination_branch_id].code,
                sku=row.sku,
                size=row.size,
                age_days=max((today - completed_date).days, 0),
                block_days=min(
                    branches[row.origin_branch_id].return_block_days,
                    7,
                ),
            )
        )
    return result


def _historical_demand_rates(
    db: Session,
    batch: ExcelBatchV2,
    branches: dict[int, BranchV2],
) -> dict[tuple[int, str, str], float]:
    rule_map = get_rule_map(db)
    period_limit = max(int(rule_map.get("history_periods", 8)), 1)
    half_life = max(float(rule_map.get("history_half_life_periods", 2)), 0.25)
    prior_batches = (
        db.query(ExcelBatchV2)
        .filter(
            ExcelBatchV2.id != batch.id,
            ExcelBatchV2.completed_at.is_not(None),
            ExcelBatchV2.period_to < batch.period_from,
        )
        .order_by(ExcelBatchV2.period_to.desc())
        .limit(period_limit)
        .all()
    )
    if not prior_batches:
        return {}
    batch_by_id = {item.id: item for item in prior_batches}
    rows = (
        db.query(ExcelSaleRowV2)
        .filter(ExcelSaleRowV2.batch_id.in_(batch_by_id))
        .all()
    )
    rank_by_batch = {
        item.id: rank
        for rank, item in enumerate(prior_batches)
    }
    weighted: dict[tuple[int, str, str], float] = defaultdict(float)
    weights: dict[tuple[int, str, str], float] = defaultdict(float)
    for row in rows:
        branch = branches.get(row.branch_id)
        historic_batch = batch_by_id.get(row.batch_id)
        if branch is None or historic_batch is None:
            continue
        observed = row.days_with_stock or _operating_days(
            historic_batch.period_from,
            historic_batch.period_to,
            branch.working_days,
        )
        rate = max(row.units_sold, 0) / max(observed, 1)
        weight = 0.5 ** (rank_by_batch[row.batch_id] / half_life)
        key = (row.branch_id, row.sku, row.size)
        weighted[key] += rate * weight
        weights[key] += weight
    return {
        key: weighted[key] / weights[key]
        for key in weighted
        if weights[key] > 0
    }


def _batch_input_hash(db: Session, batch: ExcelBatchV2) -> str:
    uploads = (
        db.query(ExcelUploadV2)
        .filter(ExcelUploadV2.batch_id == batch.id)
        .order_by(ExcelUploadV2.scope_key.asc())
        .all()
    )
    payload = {
        "batch_id": batch.id,
        "period_from": batch.period_from.isoformat(),
        "period_to": batch.period_to.isoformat(),
        "uploads": [
            {
                "scope": item.scope_key,
                "sha256": item.sha256,
            }
            for item in uploads
        ],
        "rules": get_rule_map(db),
    }
    encoded = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _metadata_by_variant(
    db: Session,
    batch: ExcelBatchV2,
) -> dict[tuple[str, str], dict]:
    result: dict[tuple[str, str], dict] = {}
    rows = (
        db.query(ExcelStockRowV2)
        .filter(ExcelStockRowV2.batch_id == batch.id)
        .all()
    )
    for row in rows:
        result.setdefault(
            (row.sku, row.size),
            {
                "brand": row.brand,
                "description": row.description,
                "category": row.category,
                "discipline": row.discipline,
                "gender": row.gender,
                "size_system": row.size_system,
                "group_1": row.group_1,
                "group_2": row.group_2,
            },
        )
    for row in (
        db.query(ExcelSaleRowV2)
        .filter(ExcelSaleRowV2.batch_id == batch.id)
        .all()
    ):
        current = result.setdefault((row.sku, row.size), {})
        current["brand"] = current.get("brand") or row.brand
        current["description"] = (
            current.get("description") or row.description
        )
        for field in (
            "category",
            "discipline",
            "gender",
            "size_system",
            "group_1",
            "group_2",
        ):
            current[field] = current.get(field) or getattr(row, field)
    return result


def _audit_upload(
    db: Session,
    actor: UserV2,
    batch: ExcelBatchV2,
    upload: ExcelUploadV2,
) -> None:
    record_audit(
        db,
        actor_user_id=actor.id,
        action="EXCEL_FILE_UPLOADED",
        entity_type="EXCEL_BATCH",
        entity_id=batch.id,
        payload={
            "scope": upload.scope_key,
            "sha256": upload.sha256,
            "rows": upload.row_count,
        },
    )


def _require_manager(actor: UserV2) -> None:
    if actor.role not in MANAGER_ROLES:
        raise PermissionError(
            "Solo el propietario o un administrador pueden realizar esta acción"
        )


def _operational_destination_stock(row: ExcelStockRowV2 | None) -> int:
    if row is None:
        return 0
    return max(
        row.physical_stock
        + row.inbound_stock
        - row.reserved_stock
        - row.outbound_stock,
        0,
    )


def _operating_days(
    start: date,
    end: date,
    working_days: list[int] | None,
) -> int:
    # Los calendarios viven en la sucursal. El fallback de 7 dÃ­as evita
    # imponer silenciosamente el antiguo supuesto de lunes a sÃ¡bado.
    allowed = set(working_days or range(7))
    current = start
    count = 0
    while current <= end:
        if current.weekday() in allowed:
            count += 1
        current += timedelta(days=1)
    return count


def _shipment_weekdays(rule_map: dict) -> set[int]:
    raw = rule_map.get("shipment_weekdays", [0, 2, 4])
    try:
        weekdays = {int(day) for day in raw}
    except (TypeError, ValueError):
        weekdays = set()
    if not weekdays or any(day < 0 or day > 6 for day in weekdays):
        raise ValueError("shipment_weekdays debe contener dÃ­as entre 0 y 6")
    return weekdays


def _working_days_through_freight_cycles(
    *,
    start: date,
    working_days: list[int] | None,
    shipment_weekdays: set[int],
    cycles: int,
) -> int:
    end = start
    for _ in range(max(cycles, 1)):
        end = _next_freight_day(end, shipment_weekdays)
    return max(_operating_days(start, end, working_days), 1)


def _analysis_reference_date(batch: ExcelBatchV2) -> date:
    """Anchor logistics to the stock cut so a batch is reproducible."""
    if batch.stock_snapshot_at is not None:
        return batch.stock_snapshot_at.date()
    return batch.period_to


def _next_freight_day(
    after: date,
    shipment_weekdays: set[int] | None = None,
) -> date:
    allowed = shipment_weekdays or {0, 2, 4}
    current = after + timedelta(days=1)
    while current.weekday() not in allowed:
        current += timedelta(days=1)
    return current


def _active_commitments(
    db: Session,
) -> tuple[dict[tuple[int, str, str], int], dict[tuple[int, str, str], int]]:
    active_statuses = {
        "RECOMMENDED",
        "REQUESTED",
        "APPROVED",
        "PREPARING",
        "DISPATCHED",
        "PARTIALLY_RECEIVED",
    }
    rows = db.query(TransferV2).filter(TransferV2.status.in_(active_statuses)).all()
    outgoing: dict[tuple[int, str, str], int] = defaultdict(int)
    incoming: dict[tuple[int, str, str], int] = defaultdict(int)
    for row in rows:
        committed = (
            row.dispatched_quantity
            if row.status in {"DISPATCHED", "PARTIALLY_RECEIVED"}
            else row.approved_quantity
            if row.status in {"APPROVED", "PREPARING"}
            else row.requested_quantity
        )
        remaining = max((committed or row.requested_quantity) - (row.received_quantity or 0), 0)
        if remaining <= 0:
            continue
        outgoing[(row.origin_branch_id, row.sku, row.size)] += remaining
        incoming[(row.destination_branch_id, row.sku, row.size)] += remaining
    return dict(outgoing), dict(incoming)


def _style_sheet(sheet) -> None:
    if sheet.max_row < 1:
        return
    fill = PatternFill("solid", fgColor="17365D")
    for cell in sheet[1]:
        cell.fill = fill
        cell.font = Font(color="FFFFFF", bold=True)
        cell.alignment = Alignment(horizontal="center", vertical="center")
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions
    for column in range(1, sheet.max_column + 1):
        max_length = max(
            len(str(sheet.cell(row=row, column=column).value or ""))
            for row in range(1, min(sheet.max_row, 500) + 1)
        )
        sheet.column_dimensions[get_column_letter(column)].width = min(
            max(max_length + 2, 11),
            42,
        )


def _branch_name(
    branches: dict[str, BranchV2],
    code: str,
) -> str:
    branch = branches.get(code)
    return branch.name if branch else code


def _normalize_header(value: object) -> str:
    text = "" if value is None else str(value).strip()
    text = unicodedata.normalize("NFKD", text)
    text = "".join(
        char
        for char in text
        if not unicodedata.combining(char)
    )
    return re.sub(r"[^A-Z0-9]+", "_", text.upper()).strip("_")


def _value(values: tuple, index: int | None):
    if index is None or index >= len(values):
        return None
    return values[index]


def _sku_and_item_id(
    values: tuple,
    fields: dict[str, int | None],
) -> tuple[str, str | None]:
    source_item_id = _optional_text(_value(values, fields.get("item_id")))
    sku = _optional_text(_value(values, fields.get("sku")))
    if sku:
        return sku, source_item_id
    if source_item_id:
        return f"TS:{source_item_id}", source_item_id
    raise ValueError("SKU e ID de artÃ­culo vacÃ­os")


def _row_is_empty(values: tuple) -> bool:
    return all(value in (None, "") for value in values)


def _required_text(value: object, field: str) -> str:
    text = _optional_text(value)
    if not text:
        raise ValueError(f"{field} vacío")
    return text


def _optional_text(value: object) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text or text.lower() == "nan":
        return None
    return text


def _non_negative_int(value: object, field: str) -> int:
    number = _integer(value, field)
    if number < 0:
        raise ValueError(f"{field} debe ser un entero no negativo")
    return number


def _integer(value: object, field: str) -> int:
    number = _number(value, field)
    if not number.is_integer():
        raise ValueError(f"{field} debe ser un entero")
    return int(number)


def _number(value: object, field: str) -> float:
    try:
        number = float(str(value).replace(",", "."))
    except (TypeError, ValueError) as error:
        raise ValueError(f"{field} debe ser numérico") from error
    if not math.isfinite(number):
        raise ValueError(f"{field} debe ser un número finito")
    return number


def _optional_number(value: object, field: str) -> float | None:
    if value in (None, ""):
        return None
    return _number(value, field)


def _days_since_last_sale(value: object) -> int | None:
    if value in (None, ""):
        return None
    number = _non_negative_int(value, "DDUV")
    # TS usa este valor como centinela para "sin venta registrada".
    return None if number >= 999_999 else number


def _optional_positive_int(value: object, field: str) -> int | None:
    if value in (None, ""):
        return None
    number = _non_negative_int(value, field)
    if number < 1:
        raise ValueError(f"{field} debe ser mayor a cero")
    return number


def _as_date(value: object, field: str) -> date:
    if value in (None, ""):
        raise ValueError(f"{field} es obligatorio")
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value).strip()
    for parser in (
        date.fromisoformat,
        lambda item: datetime.strptime(item, "%d/%m/%Y").date(),
    ):
        try:
            return parser(text)
        except ValueError:
            continue
    raise ValueError(f"{field} debe ser una fecha válida")


def _as_datetime(value: object) -> datetime | None:
    if value in (None, ""):
        return None
    if isinstance(value, datetime):
        parsed = value
    elif isinstance(value, date):
        parsed = datetime.combine(value, datetime.min.time())
    else:
        text = str(value).strip()
        try:
            parsed = datetime.fromisoformat(text)
        except ValueError as error:
            raise ValueError(
                "FECHA_CORTE debe ser una fecha válida"
            ) from error
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _snapshot_from_filename(filename: str) -> datetime | None:
    normalized = _normalize_header(Path(filename).stem)
    months = {
        "ENERO": 1, "FEBRERO": 2, "MARZO": 3, "ABRIL": 4,
        "MAYO": 5, "JUNIO": 6, "JULIO": 7, "AGOSTO": 8,
        "SEPTIEMBRE": 9, "OCTUBRE": 10, "NOVIEMBRE": 11,
        "DICIEMBRE": 12,
    }
    for month_name, month in months.items():
        match = re.search(
            rf"(?:AL[\s_]+)?(\d{{1,2}})[\s_]+(?:DE[\s_]+)?{month_name}"
            rf"(?:[\s_]+(?:DE[\s_]+)?(\d{{4}}))?",
            normalized,
        )
        if match:
            year = int(match.group(2) or date.today().year)
            try:
                parsed = datetime(year, month, int(match.group(1)))
            except ValueError:
                return None
            return parsed.replace(tzinfo=timezone.utc)
    return None
