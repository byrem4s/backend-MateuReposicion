from datetime import date, datetime, timedelta, timezone

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.authorization import Permission, UserRole, has_permission
from app.db.models.v2_model import (
    BranchV2,
    TransferEventV2,
    TransferV2,
    UserV2,
)
from app.services.audit_service import record_audit
from app.services.v2_notification_service import notify_branch_managers
from app.services.v2_rule_service import get_rule_map


EDITABLE_STATUSES = {
    "REQUESTED",
    "RECOMMENDED",
    "APPROVED",
    "PREPARING",
}
REJECTABLE_STATUSES = EDITABLE_STATUSES


def create_transfer(
    db: Session,
    *,
    actor: UserV2,
    origin_branch_id: int,
    destination_branch_id: int,
    sku: str,
    size: str,
    needed_quantity: int,
    requested_quantity: int,
    recommendation_id: int | None = None,
    transfer_type: str = "F8",
    initial_status: str = "RECOMMENDED",
    request_note: str | None = None,
    estimated_delivery_date: date | None = None,
    commit: bool = True,
) -> TransferV2:
    is_customer_request = transfer_type == "CUSTOMER_REQUEST"
    if not is_customer_request and not has_permission(
        actor.role,
        Permission.APPROVE_TRANSFER,
    ):
        raise PermissionError("No tenés permiso para crear transferencias")
    if is_customer_request and actor.role not in {
        UserRole.BRANCH_MANAGER.value,
        UserRole.WAREHOUSE.value,
    }:
        raise PermissionError("Solo encargados y depósito pueden pedir productos")
    if origin_branch_id == destination_branch_id:
        raise ValueError("El origen y el destino deben ser diferentes")
    if needed_quantity <= 0 or requested_quantity <= 0:
        raise ValueError("Las cantidades deben ser mayores que cero")
    _require_branch(db, origin_branch_id)
    _require_branch(db, destination_branch_id)

    transfer = TransferV2(
        recommendation_id=recommendation_id,
        origin_branch_id=origin_branch_id,
        destination_branch_id=destination_branch_id,
        sku=sku.strip(),
        size=size.strip(),
        transfer_type=transfer_type,
        status=initial_status,
        fulfillment_status=_fulfillment(
            requested_quantity,
            needed_quantity,
        ),
        needed_quantity=needed_quantity,
        requested_quantity=requested_quantity,
        request_note=request_note.strip() if request_note else None,
        estimated_delivery_date=(
            estimated_delivery_date
            or _default_delivery_date(db, origin_branch_id)
        ),
        created_by_id=actor.id,
    )
    db.add(transfer)
    db.flush()
    _record_event(
        db,
        transfer=transfer,
        actor=actor,
        event_type="CREATED",
        from_status=None,
        to_status=initial_status,
        payload={
            "needed_quantity": needed_quantity,
            "requested_quantity": requested_quantity,
        },
    )
    record_audit(
        db,
        actor_user_id=actor.id,
        action="TRANSFER_CREATED",
        entity_type="TRANSFER",
        entity_id=transfer.public_id,
    )
    if commit:
        db.commit()
        db.refresh(transfer)
    return transfer


def list_transfers(
    db: Session,
    *,
    actor: UserV2,
    status: str | None = None,
) -> list[TransferV2]:
    query = db.query(TransferV2)
    if actor.role == UserRole.BRANCH_MANAGER.value:
        if actor.branch_id is None:
            return []
        query = query.filter(
            or_(
                TransferV2.origin_branch_id == actor.branch_id,
                TransferV2.destination_branch_id == actor.branch_id,
            )
        )
    if status:
        query = query.filter(TransferV2.status == status.upper())
    return query.order_by(TransferV2.created_at.desc()).all()


def get_transfer_for_actor(
    db: Session,
    *,
    actor: UserV2,
    transfer_id: int,
) -> TransferV2:
    transfer = db.get(TransferV2, transfer_id)
    if transfer is None:
        raise LookupError("Transferencia inexistente")
    if (
        actor.role == UserRole.BRANCH_MANAGER.value
        and actor.branch_id
        not in {
            transfer.origin_branch_id,
            transfer.destination_branch_id,
        }
    ):
        raise PermissionError("La transferencia no pertenece a tu sucursal")
    return transfer


def approve_transfer(
    db: Session,
    *,
    actor: UserV2,
    transfer: TransferV2,
    approved_quantity: int | None,
    expected_version: int,
) -> TransferV2:
    _require_transfer_operation_permission(
        actor,
        transfer,
        Permission.APPROVE_TRANSFER,
    )
    _require_version(transfer, expected_version)
    if transfer.status not in {"RECOMMENDED", "REQUESTED"}:
        raise ValueError("Solo se puede aprobar una recomendación pendiente")
    quantity = (
        approved_quantity
        if approved_quantity is not None
        else transfer.requested_quantity
    )
    if quantity <= 0:
        raise ValueError("La cantidad aprobada debe ser mayor que cero")
    if transfer.transfer_type == "CUSTOMER_REQUEST":
        if quantity > transfer.requested_quantity:
            raise ValueError(
                "No se puede aprobar más de lo solicitado para la venta"
            )
        # Import local para evitar el ciclo entre creación y operación del pedido.
        from app.services.customer_request_service import (
            validate_customer_request_stock,
        )

        validate_customer_request_stock(
            db,
            transfer=transfer,
            quantity=quantity,
        )
    previous = transfer.status
    transfer.approved_quantity = quantity
    transfer.fulfillment_status = _fulfillment(
        quantity,
        transfer.needed_quantity,
    )
    transfer.status = "APPROVED"
    transfer.approved_by_id = actor.id
    transfer.approved_at = datetime.now(timezone.utc)
    _advance_version(transfer)
    _record_event(
        db,
        transfer=transfer,
        actor=actor,
        event_type="APPROVED",
        from_status=previous,
        to_status=transfer.status,
        payload={"approved_quantity": quantity},
    )
    result = _commit_transfer(db, transfer, actor, "TRANSFER_APPROVED")
    _notify_customer_request(
        db,
        transfer=result,
        notification_type="CUSTOMER_REQUEST_APPROVED",
        title="Pedido aprobado",
        message=(
            f"{result.requested_quantity} unidad(es) de {result.sku}, "
            f"talle {result.size}, fueron aprobadas."
        ),
        branch_id=result.destination_branch_id,
    )
    return result


def modify_transfer_quantity(
    db: Session,
    *,
    actor: UserV2,
    transfer: TransferV2,
    quantity: int,
    expected_version: int,
) -> TransferV2:
    _require_permission(actor, Permission.MODIFY_TRANSFER_QUANTITY)
    _require_version(transfer, expected_version)
    if transfer.status not in EDITABLE_STATUSES:
        raise ValueError("La cantidad ya no se puede modificar")
    if quantity <= 0:
        raise ValueError("La cantidad debe ser mayor que cero")
    if transfer.status in {"RECOMMENDED", "REQUESTED"}:
        transfer.requested_quantity = quantity
    else:
        transfer.approved_quantity = quantity
    transfer.fulfillment_status = _fulfillment(
        quantity,
        transfer.needed_quantity,
    )
    _advance_version(transfer)
    _record_event(
        db,
        transfer=transfer,
        actor=actor,
        event_type="QUANTITY_CHANGED",
        from_status=transfer.status,
        to_status=transfer.status,
        payload={"quantity": quantity},
    )
    return _commit_transfer(
        db,
        transfer,
        actor,
        "TRANSFER_QUANTITY_CHANGED",
    )


def start_preparation(
    db: Session,
    *,
    actor: UserV2,
    transfer: TransferV2,
    expected_version: int,
) -> TransferV2:
    _require_transfer_operation_permission(
        actor,
        transfer,
        Permission.DISPATCH_TRANSFER,
    )
    _require_version(transfer, expected_version)
    if transfer.status != "APPROVED":
        raise ValueError("La transferencia debe estar aprobada")
    result = _change_status(
        db,
        actor=actor,
        transfer=transfer,
        new_status="PREPARING",
        event_type="PREPARATION_STARTED",
        audit_action="TRANSFER_PREPARATION_STARTED",
    )
    return result


def dispatch_transfer(
    db: Session,
    *,
    actor: UserV2,
    transfer: TransferV2,
    dispatched_quantity: int | None,
    expected_version: int,
) -> TransferV2:
    _require_transfer_operation_permission(
        actor,
        transfer,
        Permission.DISPATCH_TRANSFER,
    )
    _require_version(transfer, expected_version)
    if transfer.status not in {"APPROVED", "PREPARING"}:
        raise ValueError("La transferencia no está lista para despacho")
    approved = transfer.approved_quantity or transfer.requested_quantity
    quantity = (
        dispatched_quantity
        if dispatched_quantity is not None
        else approved
    )
    if quantity <= 0:
        raise ValueError("La cantidad despachada debe ser mayor que cero")
    if quantity > approved:
        raise ValueError("No se puede despachar más de la cantidad aprobada")
    transfer.dispatched_quantity = quantity
    transfer.fulfillment_status = _fulfillment(
        quantity,
        transfer.needed_quantity,
    )
    previous = transfer.status
    transfer.status = "DISPATCHED"
    transfer.dispatched_at = datetime.now(timezone.utc)
    _advance_version(transfer)
    _record_event(
        db,
        transfer=transfer,
        actor=actor,
        event_type="DISPATCHED",
        from_status=previous,
        to_status=transfer.status,
        payload={"dispatched_quantity": quantity},
    )
    result = _commit_transfer(db, transfer, actor, "TRANSFER_DISPATCHED")
    _notify_customer_request(
        db,
        transfer=result,
        notification_type="CUSTOMER_REQUEST_DISPATCHED",
        title="Pedido despachado",
        message=(
            f"El producto {result.sku}, talle {result.size}, ya está en camino."
        ),
        branch_id=result.destination_branch_id,
    )
    return result


def reject_transfer(
    db: Session,
    *,
    actor: UserV2,
    transfer: TransferV2,
    reason: str,
    expected_version: int,
) -> TransferV2:
    _require_permission(actor, Permission.REJECT_TRANSFER)
    _require_version(transfer, expected_version)
    if transfer.status not in REJECTABLE_STATUSES:
        raise ValueError(
            "Solo se puede rechazar antes de que la mercadería sea despachada"
        )
    if actor.role == UserRole.BRANCH_MANAGER.value and actor.branch_id not in {
        transfer.origin_branch_id,
        transfer.destination_branch_id,
    }:
        raise PermissionError("La transferencia no pertenece a tu sucursal")
    if not reason.strip():
        raise ValueError("El motivo del rechazo es obligatorio")
    transfer.rejection_reason = reason.strip()
    result = _change_status(
        db,
        actor=actor,
        transfer=transfer,
        new_status="REJECTED",
        event_type="REJECTED",
        audit_action="TRANSFER_REJECTED",
        payload={"reason": transfer.rejection_reason},
    )
    _notify_customer_request(
        db,
        transfer=result,
        notification_type="CUSTOMER_REQUEST_REJECTED",
        title="Pedido rechazado",
        message=f"El pedido de {result.sku}, talle {result.size}, fue rechazado.",
        branch_id=result.destination_branch_id,
    )
    return result


def receive_transfer(
    db: Session,
    *,
    actor: UserV2,
    transfer: TransferV2,
    received_quantity: int,
    discrepancy_note: str | None,
    expected_version: int,
) -> TransferV2:
    _require_permission(actor, Permission.RECEIVE_TRANSFER)
    _require_version(transfer, expected_version)
    if transfer.status not in {"DISPATCHED", "PARTIALLY_RECEIVED"}:
        raise ValueError("La transferencia todavía no fue despachada")
    if (
        actor.role == UserRole.BRANCH_MANAGER.value
        and actor.branch_id != transfer.destination_branch_id
    ):
        raise PermissionError(
            "Solo la sucursal de destino puede confirmar la recepción"
        )
    dispatched = transfer.dispatched_quantity or 0
    if not 0 <= received_quantity <= dispatched:
        raise ValueError(
            "La cantidad recibida debe estar entre cero y lo despachado"
        )
    transfer.received_quantity = received_quantity
    transfer.discrepancy_note = (
        discrepancy_note.strip()
        if discrepancy_note
        else None
    )
    previous = transfer.status
    if received_quantity == dispatched and dispatched > 0:
        transfer.status = "COMPLETED"
        transfer.completed_at = datetime.now(timezone.utc)
    else:
        if not transfer.discrepancy_note:
            raise ValueError(
                "Las recepciones parciales requieren una observación"
            )
        transfer.status = "PARTIALLY_RECEIVED"
    _advance_version(transfer)
    _record_event(
        db,
        transfer=transfer,
        actor=actor,
        event_type="RECEIVED",
        from_status=previous,
        to_status=transfer.status,
        payload={
            "received_quantity": received_quantity,
            "discrepancy_note": transfer.discrepancy_note,
        },
    )
    result = _commit_transfer(db, transfer, actor, "TRANSFER_RECEIVED")
    if result.status == "COMPLETED":
        _notify_customer_request(
            db,
            transfer=result,
            notification_type="CUSTOMER_REQUEST_RECEIVED",
            title="Pedido recibido",
            message=(
                f"Se confirmó la recepción de {result.sku}, talle {result.size}."
            ),
            branch_id=result.origin_branch_id,
        )
    return result


def serialize_transfer(
    db: Session,
    transfer: TransferV2,
) -> dict:
    origin = db.get(BranchV2, transfer.origin_branch_id)
    destination = db.get(BranchV2, transfer.destination_branch_id)
    events = (
        db.query(TransferEventV2)
        .filter(TransferEventV2.transfer_id == transfer.id)
        .order_by(TransferEventV2.created_at.asc())
        .all()
    )
    return {
        "id": transfer.id,
        "public_id": transfer.public_id,
        "recommendation_id": transfer.recommendation_id,
        "origin_branch_id": transfer.origin_branch_id,
        "origin_branch": origin.name if origin else "",
        "destination_branch_id": transfer.destination_branch_id,
        "destination_branch": destination.name if destination else "",
        "sku": transfer.sku,
        "size": transfer.size,
        "transfer_type": transfer.transfer_type,
        "status": transfer.status,
        "fulfillment_status": transfer.fulfillment_status,
        "needed_quantity": transfer.needed_quantity,
        "requested_quantity": transfer.requested_quantity,
        "approved_quantity": transfer.approved_quantity,
        "dispatched_quantity": transfer.dispatched_quantity,
        "received_quantity": transfer.received_quantity,
        "rejection_reason": transfer.rejection_reason,
        "discrepancy_note": transfer.discrepancy_note,
        "request_note": transfer.request_note,
        "estimated_delivery_date": transfer.estimated_delivery_date,
        "version": transfer.version,
        "created_at": transfer.created_at,
        "approved_at": transfer.approved_at,
        "dispatched_at": transfer.dispatched_at,
        "completed_at": transfer.completed_at,
        "updated_at": transfer.updated_at,
        "events": [
            {
                "id": event.id,
                "event_type": event.event_type,
                "from_status": event.from_status,
                "to_status": event.to_status,
                "payload": event.payload,
                "actor_user_id": event.actor_user_id,
                "created_at": event.created_at,
            }
            for event in events
        ],
    }


def _change_status(
    db: Session,
    *,
    actor: UserV2,
    transfer: TransferV2,
    new_status: str,
    event_type: str,
    audit_action: str,
    payload: dict | None = None,
) -> TransferV2:
    previous = transfer.status
    transfer.status = new_status
    _advance_version(transfer)
    _record_event(
        db,
        transfer=transfer,
        actor=actor,
        event_type=event_type,
        from_status=previous,
        to_status=new_status,
        payload=payload,
    )
    return _commit_transfer(db, transfer, actor, audit_action)


def _record_event(
    db: Session,
    *,
    transfer: TransferV2,
    actor: UserV2,
    event_type: str,
    from_status: str | None,
    to_status: str,
    payload: dict | None = None,
) -> None:
    db.add(
        TransferEventV2(
            transfer_id=transfer.id,
            event_type=event_type,
            from_status=from_status,
            to_status=to_status,
            payload=payload or {},
            actor_user_id=actor.id,
        )
    )


def _commit_transfer(
    db: Session,
    transfer: TransferV2,
    actor: UserV2,
    audit_action: str,
) -> TransferV2:
    record_audit(
        db,
        actor_user_id=actor.id,
        action=audit_action,
        entity_type="TRANSFER",
        entity_id=transfer.public_id,
        payload={
            "status": transfer.status,
            "version": transfer.version,
        },
    )
    db.commit()
    db.refresh(transfer)
    return transfer


def _advance_version(transfer: TransferV2) -> None:
    transfer.version += 1


def _require_version(
    transfer: TransferV2,
    expected_version: int,
) -> None:
    if transfer.version != expected_version:
        raise RuntimeError(
            "La transferencia cambió; actualizá la pantalla antes de continuar"
        )


def _require_permission(
    actor: UserV2,
    permission: Permission,
) -> None:
    if not has_permission(actor.role, permission):
        raise PermissionError("No tenés permiso para realizar esta acción")


def _require_transfer_operation_permission(
    actor: UserV2,
    transfer: TransferV2,
    permission: Permission,
) -> None:
    if has_permission(actor.role, permission):
        return
    if (
        transfer.transfer_type == "CUSTOMER_REQUEST"
        and actor.role == UserRole.BRANCH_MANAGER.value
        and actor.branch_id == transfer.origin_branch_id
        and permission in {
            Permission.APPROVE_TRANSFER,
            Permission.DISPATCH_TRANSFER,
        }
    ):
        return
    raise PermissionError("No tenés permiso para realizar esta acción")


def _notify_customer_request(
    db: Session,
    *,
    transfer: TransferV2,
    notification_type: str,
    title: str,
    message: str,
    branch_id: int,
) -> None:
    if transfer.transfer_type != "CUSTOMER_REQUEST":
        return
    notify_branch_managers(
        db,
        branch_id=branch_id,
        notification_type=notification_type,
        title=title,
        message=message,
        transfer_id=transfer.id,
        dedupe_suffix=(
            f"customer:{transfer.id}:{notification_type.lower()}"
        ),
    )
    db.commit()


def _default_delivery_date(db: Session, origin_branch_id: int) -> date:
    raw_weekdays = get_rule_map(db).get("shipment_weekdays", [0, 2, 4])
    weekdays = {int(day) for day in raw_weekdays}
    if not weekdays or any(day < 0 or day > 6 for day in weekdays):
        raise ValueError("La configuraciÃ³n de dÃ­as de flete es invÃ¡lida")
    origin = _require_branch(db, origin_branch_id)
    first_leg = _next_freight_date(date.today(), weekdays)
    if origin.is_depot:
        return first_leg
    return _next_freight_date(first_leg + timedelta(days=1), weekdays)


def _next_freight_date(start: date, weekdays: set[int]) -> date:
    value = start
    while value.weekday() not in weekdays:
        value += timedelta(days=1)
    return value


def _require_branch(db: Session, branch_id: int) -> BranchV2:
    branch = db.get(BranchV2, branch_id)
    if branch is None or not branch.active:
        raise ValueError("La sucursal no existe o está inactiva")
    return branch


def _fulfillment(quantity: int, needed: int) -> str:
    if quantity >= needed:
        return "COMPLETE"
    if quantity > 0:
        return "PARTIAL"
    return "UNFILLED"
