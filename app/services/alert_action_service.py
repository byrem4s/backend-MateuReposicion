from app.db.repositories.analysis_snapshot_repository import (
    get_latest_analysis_snapshot
)

from app.services.f8_draft_service import (
    add_row_to_draft,
    get_draft_by_id,
    get_latest_draft,
    update_row_in_draft
)

from app.services.f8_validation_service import (
    find_duplicate_row,
    get_product_sources,
    normalize_branch_key,
    normalize_key
)

from app.services.notification_service import (
    notify_recommendation_added_to_f8
)


def get_alert_recommendation(
    risk_key
):

    snapshot = get_latest_analysis_snapshot()

    if snapshot is None:
        return None

    # Import local para evitar dependencias circulares durante el arranque.
    from app.services.analytics_service import (
        get_alert_case_data
    )

    risk = get_alert_case_data(
        risk_key=risk_key
    )

    if risk is None:
        return None

    latest_draft = get_latest_draft()

    draft_matches_execution = (
        latest_draft is not None
        and latest_draft.get("execution_id") == snapshot.execution_id
    )

    draft_id = (
        latest_draft.get("id")
        if draft_matches_execution
        else None
    )

    action = build_action_from_risk(
        risk=risk,
        draft_id=draft_id
    )

    residual_need = safe_int(
        risk.get("residual_need")
    )

    can_add_to_f8 = (
        draft_matches_execution
        and latest_draft.get("status") != "CONFIRMED"
        and action["is_actionable"]
        and action["quantity"] > 0
        and residual_need > 0
    )

    # Puede existir una fila automática con el mismo origen/destino. En ese
    # caso la acción excepcional debe aumentar esa fila, no bloquearse por
    # duplicado. La validación posterior limita la suma al stock físico real.
    already_added = False

    if residual_need <= 0:
        action["message"] = "La necesidad ya está cubierta por el F8 actual."

    elif not draft_matches_execution:
        action["message"] = (
            "No hay un F8 editable asociado a esta ejecución."
        )

    elif latest_draft.get("status") == "CONFIRMED":
        action["message"] = "El F8 ya fue confirmado y no puede modificarse."

    recommendation = {
        "risk_key": risk_key,
        "priority": risk.get("priority", "MEDIUM"),
        "action_type": action["action_type"],
        "title": build_recommendation_title(
            risk=risk,
            action=action
        ),
        "reason": build_recommendation_reason(
            risk=risk,
            action=action
        ),
        "confidence": action.get(
            "confidence",
            "LOW"
        ),
        "branch": risk.get("branch", ""),
        "product_code": risk.get("product_code", ""),
        "size": str(
            risk.get("size", "")
        ),
        "sold": safe_int(
            risk.get("sold")
        ),
        "stock": safe_int(
            risk.get("stock")
        ),
        "needed": safe_int(
            risk.get("needed")
        ),
        "residual_need": residual_need,
        "suggested_origin": action["origin"],
        "suggested_destination": action["destination"],
        "suggested_quantity": action["quantity"],
        "can_add_to_f8": can_add_to_f8,
        "already_added": already_added,
        "action_message": action["message"],
        "draft_id": draft_id
    }

    return recommendation


def add_alert_recommendation_to_f8(
    risk_key,
    payload
):

    recommendation = get_alert_recommendation(
        risk_key
    )

    if recommendation is None:
        return None

    if recommendation.get("already_added"):
        raise ValueError(
            "Esta acción alternativa ya fue agregada al F8"
        )

    if not recommendation.get("can_add_to_f8"):
        raise ValueError(
            recommendation.get(
                "action_message",
                "La acción alternativa no se puede agregar al F8"
            )
        )

    draft_id = (
        payload.get("draft_id")
        or recommendation.get("draft_id")
    )

    if draft_id is None:
        raise ValueError(
            "No hay F8 Draft disponible"
        )

    draft = get_draft_by_id(
        draft_id
    )

    if draft is None:
        raise ValueError(
            "F8 Draft no encontrado"
        )

    if draft.get("status") == "CONFIRMED":
        raise ValueError(
            "No se puede agregar una acción a un F8 confirmado"
        )

    suggested_quantity = safe_int(
        recommendation.get("suggested_quantity")
    )

    requested_quantity = safe_int(
        payload.get("quantity")
        if payload.get("quantity") is not None
        else suggested_quantity
    )

    if requested_quantity <= 0:
        raise ValueError(
            "La cantidad debe ser mayor a 0"
        )

    if requested_quantity > suggested_quantity:
        raise ValueError(
            f"La cantidad máxima permitida para esta acción es {suggested_quantity}."
        )

    suggested_origin = recommendation.get(
        "suggested_origin",
        ""
    )

    suggested_destination = recommendation.get(
        "suggested_destination",
        ""
    )

    payload_origin = payload.get("origin")
    payload_destination = payload.get("destination")

    if payload_origin and normalize_branch_key(payload_origin) != normalize_branch_key(suggested_origin):
        raise ValueError(
            "El origen debe coincidir con la alternativa validada."
        )

    if payload_destination and normalize_branch_key(payload_destination) != normalize_branch_key(suggested_destination):
        raise ValueError(
            "El destino debe coincidir con la alternativa validada."
        )

    row_data = {
        "origin": suggested_origin,
        "brand": "",
        "code": recommendation.get("product_code"),
        "article": "",
        "description": (
            payload.get("description")
            or recommendation.get("action_message")
            or recommendation.get("reason")
        ),
        "destination": suggested_destination,
        "size": (
            payload.get("size")
            or recommendation.get("size")
        ),
        "quantity": requested_quantity
    }

    existing_row = find_duplicate_row(
        draft_id=draft_id,
        origin=suggested_origin,
        destination=suggested_destination,
        code=recommendation.get("product_code", ""),
        size=str(
            row_data["size"]
        )
    )

    if existing_row is not None:

        updated_draft = update_row_in_draft(
            draft_id=draft_id,
            row_id=existing_row.id,
            data={
                "quantity": safe_int(
                    existing_row.quantity
                ) + requested_quantity
            }
        )

    else:

        updated_draft = add_row_to_draft(
            draft_id=draft_id,
            data=row_data
        )

    try:

        notify_recommendation_added_to_f8(
            execution_id=updated_draft.get(
                "execution_id"
            ),
            draft_id=draft_id,
            risk_key=risk_key,
            product_code=recommendation.get(
                "product_code"
            ),
            size=recommendation.get(
                "size"
            ),
            quantity=requested_quantity
        )

    except Exception:
        pass

    updated_recommendation = dict(
        recommendation
    )

    updated_recommendation["already_added"] = True
    updated_recommendation["can_add_to_f8"] = False
    updated_recommendation["residual_need"] = max(
        safe_int(
            recommendation.get("residual_need")
        ) - requested_quantity,
        0
    )
    updated_recommendation["action_message"] = (
        "Acción alternativa agregada al F8 correctamente."
    )

    return {
        "recommendation": updated_recommendation,
        "draft": updated_draft,
        "message": "Acción alternativa agregada al F8 correctamente"
    }


def build_action_from_risk(
    risk,
    draft_id
):

    residual_need = safe_int(
        risk.get("residual_need")
    )

    branch = str(
        risk.get(
            "branch",
            ""
        )
    )

    action_type = str(
        risk.get(
            "alternative_action_type",
            "MANUAL_REVIEW"
        )
    ).upper()

    message = (
        risk.get("alternative_message")
        or "Revisión manual requerida."
    )

    if residual_need <= 0:

        return {
            "action_type": "RESOLVED",
            "origin": "",
            "destination": branch,
            "quantity": 0,
            "available_quantity": 0,
            "is_actionable": False,
            "confidence": "HIGH",
            "message": "La necesidad ya está cubierta por el F8 actual."
        }

    if action_type != "USE_PROTECTED_STOCK":

        return {
            "action_type": "MANUAL_REVIEW",
            "origin": "",
            "destination": branch,
            "quantity": 0,
            "available_quantity": 0,
            "is_actionable": False,
            "confidence": risk.get(
                "alternative_confidence",
                "LOW"
            ),
            "message": message
        }

    origin = str(
        risk.get(
            "alternative_origin",
            ""
        )
    )

    destination = str(
        risk.get(
            "alternative_destination",
            branch
        )
    )

    stored_quantity = min(
        safe_int(
            risk.get("alternative_quantity")
        ),
        residual_need
    )

    if not origin or stored_quantity <= 0:

        return {
            "action_type": "MANUAL_REVIEW",
            "origin": "",
            "destination": destination,
            "quantity": 0,
            "available_quantity": 0,
            "is_actionable": False,
            "confidence": "LOW",
            "message": "La alternativa guardada ya no tiene cantidad disponible."
        }

    sources = get_product_sources(
        code=risk.get("product_code", ""),
        size=str(
            risk.get("size", "")
        ),
        draft_id=draft_id
    )

    source = find_source_by_branch(
        sources=sources,
        branch=origin
    )

    available_quantity = (
        safe_int(
            source.get("available_quantity")
        )
        if source is not None
        else 0
    )

    quantity = min(
        stored_quantity,
        available_quantity,
        residual_need
    )

    if quantity <= 0:

        return {
            "action_type": "MANUAL_REVIEW",
            "origin": origin,
            "destination": destination,
            "quantity": 0,
            "available_quantity": available_quantity,
            "is_actionable": False,
            "confidence": "LOW",
            "message": (
                "El stock protegido sugerido ya no está disponible. "
                "Revise el F8 manualmente."
            )
        }

    return {
        "action_type": "USE_PROTECTED_STOCK",
        "origin": origin,
        "destination": destination,
        "quantity": quantity,
        "available_quantity": available_quantity,
        "is_actionable": True,
        "confidence": risk.get(
            "alternative_confidence",
            "MEDIUM"
        ),
        "message": message
    }


def find_source_by_branch(
    sources,
    branch
):

    for source in sources or []:

        if normalize_branch_key(
            source.get("origin")
        ) == normalize_branch_key(
            branch
        ):
            return source

    return None


def build_recommendation_title(
    risk,
    action
):

    if safe_int(
        risk.get("residual_need")
    ) <= 0:
        return "Necesidad resuelta"

    if action["action_type"] == "USE_PROTECTED_STOCK" and action["is_actionable"]:
        return "Usar stock protegido"

    return "Revisión manual requerida"


def build_recommendation_reason(
    risk,
    action
):

    product_code = risk.get(
        "product_code",
        ""
    )

    size = risk.get(
        "size",
        ""
    )

    branch = risk.get(
        "branch",
        ""
    )

    needed = safe_int(
        risk.get("needed")
    )

    replenished = safe_int(
        risk.get("replenished")
    )

    residual = safe_int(
        risk.get("residual_need")
    )

    base = (
        f"Producto {product_code}, talle {size}, destino {branch}. "
        f"Necesitaba {needed}, el F8 contiene {replenished} y quedan "
        f"{residual} pendientes."
    )

    if action["is_actionable"]:
        return (
            f"{base} Alternativa excepcional validada: mover "
            f"{action['quantity']} unidad(es) desde {action['origin']}."
        )

    return f"{base} {action['message']}"


def safe_int(
    value
):

    if value is None:
        return 0

    try:
        return int(
            float(
                value
            )
        )

    except (
        TypeError,
        ValueError
    ):
        return 0
