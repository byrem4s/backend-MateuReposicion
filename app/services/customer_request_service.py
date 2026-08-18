from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.authorization import UserRole
from app.core.product_rules import normalize_size
from app.db.models.v2_model import (
    BranchV2,
    ExcelBatchV2,
    ExcelStockRowV2,
    TransferV2,
    UserV2,
)
from app.services.v2_notification_service import notify_branch_managers
from app.services.v2_transfer_service import create_transfer


ALLOWED_ROLES = {
    UserRole.BRANCH_MANAGER.value,
    UserRole.WAREHOUSE.value,
}
ACTIVE_TRANSFER_STATUSES = {
    "REQUESTED",
    "RECOMMENDED",
    "APPROVED",
    "PREPARING",
    "DISPATCHED",
    "PARTIALLY_RECEIVED",
}


def list_customer_request_options(
    db: Session,
    *,
    actor: UserV2,
) -> list[dict]:
    destination_id = _requester_branch_id(actor)
    latest = _latest_stock_rows(db)
    branches = {
        branch.id: branch
        for branch in db.query(BranchV2)
        .filter(BranchV2.active.is_(True))
        .all()
    }
    result = []
    for row in latest.values():
        origin = branches.get(row.branch_id)
        if origin is None or origin.id == destination_id:
            continue
        available = _available_quantity(db, row)
        if available < 1:
            continue
        result.append(
            {
                "origin_branch_id": origin.id,
                "origin_branch": origin.name,
                "sku": row.sku,
                "size": row.size,
                "description": row.description,
                "brand": row.brand,
                "category": row.category,
                "available_quantity": available,
            }
        )
    return sorted(
        result,
        key=lambda item: (
            item["description"] or item["sku"],
            item["size"],
            item["origin_branch"],
        ),
    )


def list_customer_request_options_page(
    db: Session,
    *,
    actor: UserV2,
    page: int,
    page_size: int,
    search: str | None = None,
    origin_branch_id: int | None = None,
    category: str | None = None,
) -> tuple[list[dict], int]:
    destination_id = _requester_branch_id(actor)
    latest_batch_id = (
        db.query(ExcelStockRowV2.batch_id)
        .join(ExcelBatchV2, ExcelBatchV2.id == ExcelStockRowV2.batch_id)
        .order_by(ExcelBatchV2.updated_at.desc())
        .limit(1)
        .scalar()
    )
    if latest_batch_id is None:
        return [], 0
    query = db.query(ExcelStockRowV2).filter(
        ExcelStockRowV2.batch_id == latest_batch_id,
        ExcelStockRowV2.branch_id != destination_id,
        ExcelStockRowV2.physical_stock > 0,
    )
    normalized_search = (search or "").strip()
    if normalized_search:
        pattern = f"%{normalized_search}%"
        branch_ids = [
            row[0] for row in db.query(BranchV2.id)
            .filter(BranchV2.name.ilike(pattern)).all()
        ]
        query = query.filter(or_(
            ExcelStockRowV2.sku.ilike(pattern),
            ExcelStockRowV2.size.ilike(pattern),
            ExcelStockRowV2.description.ilike(pattern),
            ExcelStockRowV2.brand.ilike(pattern),
            ExcelStockRowV2.branch_id.in_(branch_ids),
        ))
    if origin_branch_id is not None:
        query = query.filter(ExcelStockRowV2.branch_id == origin_branch_id)
    if category:
        query = query.filter(
            ExcelStockRowV2.category.ilike(f"%{category.strip()}%")
        )
    total = query.count()
    rows = (
        query.order_by(
            ExcelStockRowV2.description.asc(),
            ExcelStockRowV2.sku.asc(),
            ExcelStockRowV2.size.asc(),
            ExcelStockRowV2.branch_id.asc(),
        )
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    branches = {
        branch.id: branch
        for branch in db.query(BranchV2).filter(BranchV2.active.is_(True)).all()
    }
    items = []
    for row in rows:
        origin = branches.get(row.branch_id)
        if origin is None:
            continue
        available = _available_quantity(db, row)
        if available < 1:
            continue
        items.append({
            "origin_branch_id": origin.id,
            "origin_branch": origin.name,
            "sku": row.sku,
            "size": row.size,
            "description": row.description,
            "brand": row.brand,
            "category": row.category,
            "available_quantity": available,
        })
    return items, total


def create_customer_request(
    db: Session,
    *,
    actor: UserV2,
    origin_branch_id: int,
    destination_branch_id: int | None,
    sku: str,
    size: str,
    quantity: int,
    note: str | None,
) -> TransferV2:
    own_branch_id = _requester_branch_id(actor)
    destination_branch_id = destination_branch_id or own_branch_id
    if destination_branch_id != own_branch_id:
        raise PermissionError("El pedido debe llegar a tu sucursal asignada")
    if origin_branch_id == destination_branch_id:
        raise ValueError("Elegí otra sucursal como origen")
    origin = db.get(BranchV2, origin_branch_id)
    destination = db.get(BranchV2, destination_branch_id)
    if origin is None or not origin.active:
        raise LookupError("La sucursal de origen no existe o está inactiva")
    if destination is None or not destination.active:
        raise LookupError("La sucursal de destino no existe o está inactiva")
    sku = sku.strip()
    latest = _latest_stock_rows(db)
    candidates = [
        row
        for (branch_id, row_sku, _), row in latest.items()
        if branch_id == origin_branch_id and row_sku == sku
    ]
    matched = next(
        (
            row for row in candidates
            if row.size == normalize_size(
                size,
                category=row.category,
                gender=row.gender,
            )
        ),
        None,
    )
    if matched is None:
        raise LookupError("El producto y talle no existen en esa sucursal")
    available = _available_quantity(db, matched)
    if quantity > available:
        raise ValueError(
            f"La sucursal tiene {available} unidad(es) disponibles según la última carga"
        )
    transfer = create_transfer(
        db,
        actor=actor,
        origin_branch_id=origin_branch_id,
        destination_branch_id=destination_branch_id,
        sku=sku,
        size=matched.size,
        needed_quantity=quantity,
        requested_quantity=quantity,
        transfer_type="CUSTOMER_REQUEST",
        initial_status="REQUESTED",
        request_note=note,
    )
    notify_branch_managers(
        db,
        branch_id=origin_branch_id,
        notification_type="CUSTOMER_REQUESTED",
        title="Pedido inmediato para aprobar",
        message=(
            f"{destination.name} solicita {quantity} unidad(es) de "
            f"{matched.description or sku}, talle {matched.size}."
        ),
        transfer_id=transfer.id,
        dedupe_suffix=f"customer:{transfer.id}:requested",
    )
    db.commit()
    db.refresh(transfer)
    return transfer


def _requester_branch_id(actor: UserV2) -> int:
    if actor.role not in ALLOWED_ROLES:
        raise PermissionError("Solo encargados y depósito pueden pedir productos")
    if actor.branch_id is None:
        raise PermissionError("El usuario no tiene una sucursal asignada")
    return actor.branch_id


def _latest_stock_rows(db: Session) -> dict[tuple[int, str, str], ExcelStockRowV2]:
    rows = (
        db.query(ExcelStockRowV2)
        .join(ExcelBatchV2, ExcelBatchV2.id == ExcelStockRowV2.batch_id)
        .order_by(
            ExcelBatchV2.updated_at.desc(),
            ExcelStockRowV2.id.desc(),
        )
        .all()
    )
    latest: dict[tuple[int, str, str], ExcelStockRowV2] = {}
    for row in rows:
        latest.setdefault((row.branch_id, row.sku, row.size), row)
    return latest


def validate_customer_request_stock(
    db: Session,
    *,
    transfer: TransferV2,
    quantity: int,
) -> None:
    """Revalida el stock al aprobar para evitar reservas simultáneas."""
    latest = _latest_stock_rows(db)
    row = latest.get(
        (transfer.origin_branch_id, transfer.sku, transfer.size)
    )
    if row is None:
        raise ValueError(
            "El producto ya no figura en el último stock de la sucursal"
        )
    available = _available_quantity(
        db,
        row,
        exclude_transfer_id=transfer.id,
    )
    if quantity > available:
        raise ValueError(
            f"Solo quedan {available} unidad(es) disponibles; actualizá el pedido"
        )


def _available_quantity(
    db: Session,
    row: ExcelStockRowV2,
    *,
    exclude_transfer_id: int | None = None,
) -> int:
    active = (
        db.query(TransferV2)
        .filter(
            TransferV2.origin_branch_id == row.branch_id,
            TransferV2.sku == row.sku,
            TransferV2.size == row.size,
            TransferV2.status.in_(ACTIVE_TRANSFER_STATUSES),
        )
        .all()
    )
    if exclude_transfer_id is not None:
        active = [item for item in active if item.id != exclude_transfer_id]
    committed = sum(
        item.dispatched_quantity
        or item.approved_quantity
        or item.requested_quantity
        for item in active
    )
    return max(
        row.physical_stock
        - row.reserved_stock
        - row.outbound_stock
        - committed,
        0,
    )
