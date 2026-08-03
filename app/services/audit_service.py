from sqlalchemy.orm import Session

from app.db.models.v2_model import AuditEventV2


def record_audit(
    db: Session,
    *,
    actor_user_id: int | None,
    action: str,
    entity_type: str,
    entity_id: str | int | None = None,
    payload: dict | None = None,
) -> None:
    db.add(
        AuditEventV2(
            actor_user_id=actor_user_id,
            action=action,
            entity_type=entity_type,
            entity_id=str(entity_id) if entity_id is not None else None,
            payload=payload or {},
        )
    )
