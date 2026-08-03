from datetime import datetime

from app.db.repositories.notification_repository import (
    create_notification,
    get_notifications,
    get_unread_notifications_count,
    mark_all_notifications_as_read,
    mark_notification_as_read
)


NOTIFICATION_PIPELINE_COMPLETED = "PIPELINE_COMPLETED"
NOTIFICATION_PIPELINE_FAILED = "PIPELINE_FAILED"
NOTIFICATION_REPORTS_GENERATED = "REPORTS_GENERATED"

NOTIFICATION_CRITICAL_RISK = "CRITICAL_RISK"
NOTIFICATION_HIGH_RISK = "HIGH_RISK"

NOTIFICATION_F8_DRAFT_CREATED = "F8_DRAFT_CREATED"
NOTIFICATION_F8_CONFIRMED = "F8_CONFIRMED"
NOTIFICATION_RECOMMENDATION_ADDED = "RECOMMENDATION_ADDED"


def get_notifications_dashboard(
    limit=50,
    unread_only=False,
    severity=None,
    notification_type=None
):

    notifications = get_notifications(
        limit=limit,
        unread_only=unread_only,
        severity=severity,
        notification_type=notification_type
    )

    normalized = [
        normalize_notification(
            notification
        )
        for notification in notifications
    ]

    return {
        "summary": build_notifications_summary(
            normalized
        ),
        "notifications": normalized
    }


def get_unread_count():

    return {
        "unread": get_unread_notifications_count()
    }


def read_notification(
    notification_id
):

    notification = mark_notification_as_read(
        notification_id=notification_id
    )

    if notification is None:
        return None

    return normalize_notification(
        notification
    )


def read_all_notifications():

    updated = mark_all_notifications_as_read()

    return {
        "updated": updated
    }


def notify_pipeline_completed(
    execution_id
):

    return create_notification(
        notification_type=NOTIFICATION_PIPELINE_COMPLETED,
        title="Análisis completado",
        message="El análisis finalizó correctamente.",
        severity="SUCCESS",
        source="PIPELINE",
        execution_id=execution_id,
        action_url=f"/pipeline/history/{execution_id}",
        dedupe_key=f"pipeline_completed:{execution_id}"
    )


def notify_pipeline_failed(
    execution_id,
    message=None
):

    return create_notification(
        notification_type=NOTIFICATION_PIPELINE_FAILED,
        title="Error en el análisis",
        message=message or "El pipeline falló durante la ejecución.",
        severity="ERROR",
        source="PIPELINE",
        execution_id=execution_id,
        action_url=f"/pipeline/history/{execution_id}",
        dedupe_key=f"pipeline_failed:{execution_id}"
    )


def notify_reports_generated(
    execution_id,
    analysis_report=None,
    transfer_report=None
):

    return create_notification(
        notification_type=NOTIFICATION_REPORTS_GENERATED,
        title="Reportes generados",
        message="Se generaron los reportes de análisis y pedido F8.",
        severity="SUCCESS",
        source="REPORTS",
        execution_id=execution_id,
        action_url=f"/reports?execution_id={execution_id}",
        dedupe_key=f"reports_generated:{execution_id}",
        details={
            "analysis_report": str(
                analysis_report
            ) if analysis_report else None,
            "transfer_report": str(
                transfer_report
            ) if transfer_report else None
        }
    )


def notify_f8_draft_created(
    execution_id,
    draft_id,
    rows_count=0
):

    return create_notification(
        notification_type=NOTIFICATION_F8_DRAFT_CREATED,
        title="F8 borrador creado",
        message=f"Se creó un F8 editable con {rows_count} filas.",
        severity="INFO",
        source="F8",
        execution_id=execution_id,
        draft_id=draft_id,
        action_url=f"/f8-drafts/{draft_id}",
        dedupe_key=f"f8_draft_created:{draft_id}",
        details={
            "rows": rows_count
        }
    )


def notify_f8_confirmed(
    execution_id,
    draft_id
):

    return create_notification(
        notification_type=NOTIFICATION_F8_CONFIRMED,
        title="F8 confirmado",
        message="El F8 fue confirmado y se generó el archivo final.",
        severity="SUCCESS",
        source="F8",
        execution_id=execution_id,
        draft_id=draft_id,
        action_url=f"/f8-drafts/{draft_id}",
        dedupe_key=f"f8_confirmed:{draft_id}"
    )


def notify_recommendation_added_to_f8(
    execution_id,
    draft_id,
    risk_key,
    product_code=None,
    size=None,
    quantity=None
):

    return create_notification(
        notification_type=NOTIFICATION_RECOMMENDATION_ADDED,
        title="Recomendación agregada al F8",
        message=build_recommendation_added_message(
            product_code=product_code,
            size=size,
            quantity=quantity
        ),
        severity="INFO",
        source="ALERTS",
        execution_id=execution_id,
        draft_id=draft_id,
        risk_key=risk_key,
        action_url=f"/f8-drafts/{draft_id}",
        dedupe_key=f"recommendation_added:{draft_id}:{risk_key}:{quantity}",
        details={
            "product_code": product_code,
            "size": size,
            "quantity": quantity
        }
    )


def notify_risks_from_alerts_snapshot(
    execution_id,
    alerts_snapshot,
    max_notifications=5
):

    if not alerts_snapshot:
        return []

    alerts = alerts_snapshot.get(
        "alerts",
        []
    )

    created = []

    important_alerts = [
        alert
        for alert in alerts
        if str(
            alert.get("priority", "")
        ).upper() in [
            "CRITICAL",
            "HIGH"
        ]
    ]

    important_alerts = important_alerts[
        :max_notifications
    ]

    for alert in important_alerts:

        priority = str(
            alert.get("priority", "")
        ).upper()

        notification_type = (
            NOTIFICATION_CRITICAL_RISK
            if priority == "CRITICAL"
            else NOTIFICATION_HIGH_RISK
        )

        severity = (
            "ERROR"
            if priority == "CRITICAL"
            else "WARNING"
        )

        risk_key = alert.get(
            "risk_key"
        ) or alert.get(
            "id"
        )

        product_code = alert.get(
            "product_code",
            ""
        )

        size = alert.get(
            "size",
            ""
        )

        branch = alert.get(
            "branch",
            ""
        )

        notification = create_notification(
            notification_type=notification_type,
            title=(
                "Riesgo crítico detectado"
                if priority == "CRITICAL"
                else "Riesgo alto detectado"
            ),
            message=(
                f"{product_code} talle {size} en {branch}. "
                f"Stock: {alert.get('stock', 0)}. "
                f"Necesidad: {alert.get('needed', 0)}."
            ),
            severity=severity,
            source="ALERTS",
            execution_id=execution_id,
            risk_key=risk_key,
            action_url=f"/risk-details/{risk_key}",
            dedupe_key=f"risk:{execution_id}:{risk_key}",
            details=alert
        )

        created.append(
            notification
        )

    return created


def build_recommendation_added_message(
    product_code=None,
    size=None,
    quantity=None
):

    parts = []

    if product_code:
        parts.append(
            str(
                product_code
            )
        )

    if size:
        parts.append(
            f"talle {size}"
        )

    if quantity:
        parts.append(
            f"{quantity} unidades"
        )

    if not parts:
        return "Se agregó una recomendación al F8."

    return "Se agregó al F8: " + " · ".join(
        parts
    )


def build_notifications_summary(
    notifications
):

    total = len(
        notifications
    )

    unread = sum(
        1
        for item in notifications
        if not item["is_read"]
    )

    critical = sum(
        1
        for item in notifications
        if item["severity"] == "ERROR"
    )

    warnings = sum(
        1
        for item in notifications
        if item["severity"] == "WARNING"
    )

    info = sum(
        1
        for item in notifications
        if item["severity"] in [
            "INFO",
            "SUCCESS"
        ]
    )

    return {
        "total": total,
        "unread": unread,
        "critical": critical,
        "warnings": warnings,
        "info": info
    }


def normalize_notification(
    notification
):

    return {
        "id": notification.id,
        "notification_type": notification.notification_type,
        "title": notification.title,
        "message": notification.message,
        "severity": notification.severity,
        "source": notification.source,
        "is_read": bool(
            notification.is_read
        ),
        "read_at": notification.read_at,
        "execution_id": notification.execution_id,
        "draft_id": notification.draft_id,
        "risk_key": notification.risk_key,
        "action_url": notification.action_url,
        "details": notification.details or {},
        "created_at": notification.created_at,
        "time": format_notification_time(
            notification.created_at
        )
    }


def format_notification_time(
    value
):

    if value is None:
        return "-"

    now = datetime.utcnow()

    difference = now - value

    seconds = int(
        difference.total_seconds()
    )

    if seconds < 60:
        return "Ahora"

    minutes = seconds // 60

    if minutes < 60:
        return f"Hace {minutes} min"

    hours = minutes // 60

    if hours < 24:
        return f"Hace {hours} h"

    days = hours // 24

    return f"Hace {days} d"