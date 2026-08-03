from datetime import datetime

from app.db.repositories.f8_draft_repository import (
    add_f8_draft_row,
    confirm_f8_draft,
    create_f8_draft,
    delete_f8_draft_row,
    get_f8_draft_by_execution_id,
    get_f8_draft_by_id,
    get_f8_drafts,
    get_latest_f8_draft,
    update_f8_draft_row
)

from app.services.activity_log_service import (
    EVENT_F8_DRAFT_CREATED,
    EVENT_F8_ROW_ADDED,
    EVENT_F8_ROW_UPDATED,
    EVENT_F8_ROW_DELETED,
    EVENT_F8_CONFIRMED,
    log_activity
)

from app.output.excel.transfer_exporter import (
    export_transfer_sheet
)

from app.services.notification_service import (
    notify_f8_confirmed,
    notify_f8_draft_created
)

from app.services.f8_validation_service import (
    validate_f8_draft_or_raise,
    validate_f8_row_data
)

def create_draft_from_transfer_rows(
    execution_id,
    transfer_rows,
    initial_report=None
):

    draft = create_f8_draft(
        execution_id=execution_id,
        rows=transfer_rows,
        initial_report=initial_report
    )

    normalized = normalize_draft(
        draft
    )

    if normalized is not None:

        # Toda fila generada automáticamente debe llegar válida al usuario.
        # Un F8 sin filas se conserva como borrador informativo, pero no se
        # podrá confirmar hasta que tenga al menos una fila válida.
        if normalized.get("rows"):
            validate_f8_draft_or_raise(
                normalized["id"]
            )

        log_activity(
            event_type=EVENT_F8_DRAFT_CREATED,
            title="F8 borrador creado",
            description="Se creó un F8 editable a partir de las sugerencias del sistema.",
            status="DRAFT",
            severity="INFO",
            source="F8",
            execution_id=execution_id,
            draft_id=normalized["id"],
            details={
                "rows": len(
                    normalized.get("rows", [])
                ),
                "initial_report": str(
                    initial_report
                ) if initial_report else None
            }
        )

        try:

            notify_f8_draft_created(
                execution_id=execution_id,
                draft_id=normalized["id"],
                rows_count=len(
                    normalized.get("rows", [])
                )
            )

        except Exception:

            pass

    return draft


def list_f8_drafts():

    return normalize_drafts(
        get_f8_drafts()
    )


def get_latest_draft():

    return normalize_draft(
        get_latest_f8_draft()
    )


def get_draft_by_id(
    draft_id
):

    return normalize_draft(
        get_f8_draft_by_id(
            draft_id
        )
    )


def get_draft_by_execution_id(
    execution_id
):

    return normalize_draft(
        get_f8_draft_by_execution_id(
            execution_id
        )
    )


def add_row_to_draft(
    draft_id,
    data
):

    validation = validate_f8_row_data(
        draft_id=draft_id,
        data=data
    )

    if not validation["is_valid"]:
        raise ValueError(
            validation["message"]
        )

    draft = add_f8_draft_row(
        draft_id=draft_id,
        data=data
    )

    normalized = normalize_draft(
        draft
    )

    if normalized is not None:

        log_activity(
            event_type=EVENT_F8_ROW_ADDED,
            title="Fila agregada al F8",
            description="Se agregó una fila manual o recomendada al F8 borrador.",
            status="UPDATED",
            severity="INFO",
            source="F8",
            execution_id=normalized["execution_id"],
            draft_id=draft_id,
            details={
                "origin": data.get("origin"),
                "destination": data.get("destination"),
                "code": data.get("code"),
                "size": data.get("size"),
                "quantity": data.get("quantity")
            }
        )

    return normalized

def update_row_in_draft(
    draft_id,
    row_id,
    data
):

    current_draft = get_draft_by_id(
        draft_id
    )

    if current_draft is None:
        return None

    current_row = None

    for row in current_draft.get(
        "rows",
        []
    ):

        if row.get("id") == row_id:
            current_row = row
            break

    if current_row is None:
        return None

    merged_data = {
        "origin": data.get(
            "origin",
            current_row.get("origin")
        ),
        "destination": data.get(
            "destination",
            current_row.get("destination")
        ),
        "code": data.get(
            "code",
            current_row.get("code")
        ),
        "size": data.get(
            "size",
            current_row.get("size")
        ),
        "quantity": data.get(
            "quantity",
            current_row.get("quantity")
        )
    }

    validation = validate_f8_row_data(
        draft_id=draft_id,
        row_id=row_id,
        data=merged_data
    )

    if not validation["is_valid"]:
        raise ValueError(
            validation["message"]
        )

    draft = update_f8_draft_row(
        draft_id=draft_id,
        row_id=row_id,
        data=data
    )

    normalized = normalize_draft(
        draft
    )

    if normalized is not None:

        log_activity(
            event_type=EVENT_F8_ROW_UPDATED,
            title="Fila editada en F8",
            description="Se modificó una fila del F8 borrador.",
            status="UPDATED",
            severity="INFO",
            source="F8",
            execution_id=normalized["execution_id"],
            draft_id=draft_id,
            row_id=row_id,
            details=data
        )

    return normalized

def delete_row_from_draft(
    draft_id,
    row_id
):

    draft = delete_f8_draft_row(
        draft_id=draft_id,
        row_id=row_id
    )

    normalized = normalize_draft(
        draft
    )

    if normalized is not None:

        log_activity(
            event_type=EVENT_F8_ROW_DELETED,
            title="Fila eliminada del F8",
            description="Se eliminó una fila del F8 borrador.",
            status="UPDATED",
            severity="WARNING",
            source="F8",
            execution_id=normalized["execution_id"],
            draft_id=draft_id,
            row_id=row_id
        )

    return normalized


def confirm_draft(
    draft_id
):

    draft = get_f8_draft_by_id(
        draft_id
    )

    if draft is None:
        return None
    
    validate_f8_draft_or_raise(
        draft_id
    )

    rows = build_export_rows_from_draft(
        draft
    )

    timestamp = datetime.now().strftime(
        "%Y-%m-%d_%H%M%S"
    )

    file_name = (
        f"Pedido_F8_Confirmado_{timestamp}.xlsx"
    )

    final_report = export_transfer_sheet(
        rows=rows,
        file_name=file_name
    )

    confirmed = confirm_f8_draft(
        draft_id=draft_id,
        final_report=final_report
    )

    normalized = normalize_draft(
        confirmed
    )

    if normalized is not None:

        log_activity(
            event_type=EVENT_F8_CONFIRMED,
            title="F8 confirmado",
            description="El F8 fue confirmado y se generó el archivo final.",
            status="CONFIRMED",
            severity="SUCCESS",
            source="F8",
            execution_id=normalized["execution_id"],
            draft_id=draft_id,
            details={
                "final_report": str(
                    final_report
                ),
                "rows": len(
                    normalized.get("rows", [])
                )
            }
        )

        try:

            notify_f8_confirmed(
                execution_id=normalized["execution_id"],
                draft_id=draft_id
            )

        except Exception:

            pass

    return normalized


def build_export_rows_from_draft(
    draft
):

    ordered_rows = sorted(
        draft.rows,
        key=lambda row: row.row_order
    )

    rows = []

    for row in ordered_rows:

        if int(row.quantity or 0) <= 0:
            continue

        rows.append({
            "ORIGEN": row.origin or "",
            "MARCA": row.brand or "",
            "CODIGO": row.code or "",
            "ARTICULO": row.article or "",
            "DESCRIPCION": row.description or "",
            "DESTINO": row.destination or "",
            "TALLE": row.size or "",
            "CANTIDAD": int(row.quantity or 0)
        })

    return rows


def normalize_drafts(
    drafts
):

    return [
        normalize_draft(
            draft
        )
        for draft in drafts or []
    ]


def normalize_draft(
    draft
):

    if draft is None:
        return None

    rows = sorted(
        draft.rows,
        key=lambda row: row.row_order
    )

    return {
        "id": draft.id,
        "execution_id": draft.execution_id,
        "status": draft.status,
        "initial_report": draft.initial_report,
        "final_report": draft.final_report,
        "created_at": draft.created_at,
        "updated_at": draft.updated_at,
        "confirmed_at": draft.confirmed_at,
        "rows": [
            {
                "id": row.id,
                "draft_id": row.draft_id,
                "row_order": row.row_order,
                "origin": row.origin or "",
                "brand": row.brand or "",
                "code": row.code or "",
                "article": row.article or "",
                "description": row.description or "",
                "destination": row.destination or "",
                "size": row.size or "",
                "quantity": int(row.quantity or 0),
                "created_at": row.created_at,
                "updated_at": row.updated_at
            }
            for row in rows
        ]
    }