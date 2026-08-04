from datetime import datetime, timezone
import secrets
import string

from sqlalchemy.orm import Session

from app.core.authorization import UserRole
from app.core.security import hash_password, verify_password
from app.db.models.v2_model import RefreshSessionV2, UserV2
from app.services.audit_service import record_audit
from app.services.auth_service import normalize_email
from app.services.v2_notification_service import notify_roles


GENERIC_MESSAGE = (
    "Si el correo corresponde a un usuario activo, la solicitud fue enviada "
    "a los administradores. Comunicate con ellos para recibir una contraseña "
    "temporal."
)


def request_password_reset(db: Session, *, email: str) -> dict:
    user = (
        db.query(UserV2)
        .filter(
            UserV2.email == normalize_email(email),
            UserV2.active.is_(True),
        )
        .first()
    )
    if user is None or user.role == UserRole.SYSTEM_OWNER.value:
        return {"message": GENERIC_MESSAGE, "reset_token": None}

    if user.password_reset_requested_at is None:
        now = datetime.now(timezone.utc)
        user.password_reset_requested_at = now
        notify_roles(
            db,
            roles={
                UserRole.SYSTEM_OWNER.value,
                UserRole.COMPANY_ADMIN.value,
            },
            notification_type="PASSWORD_RESET_REQUESTED",
            title="Solicitud de contraseña",
            message=(
                f"{user.first_name} {user.last_name} ({user.email}) "
                "solicitó restablecer su contraseña."
            ),
            severity="WARNING",
            dedupe_suffix=(
                f"password-reset-request:{user.id}:{int(now.timestamp())}"
            ),
        )
        record_audit(
            db,
            actor_user_id=user.id,
            action="PASSWORD_RESET_REQUESTED",
            entity_type="USER",
            entity_id=user.id,
        )
        db.commit()

    return {"message": GENERIC_MESSAGE, "reset_token": None}


def reset_password_by_admin(
    db: Session,
    *,
    actor: UserV2,
    target: UserV2,
) -> str:
    actor_role = UserRole(actor.role)
    target_role = UserRole(target.role)
    if target.protected or target_role == UserRole.SYSTEM_OWNER:
        raise PermissionError(
            "La contraseña del propietario no puede restablecerse desde usuarios"
        )
    if actor_role == UserRole.COMPANY_ADMIN and target_role not in {
        UserRole.BRANCH_MANAGER,
        UserRole.WAREHOUSE,
    }:
        raise PermissionError(
            "Los jefes sólo pueden restablecer encargados y depósito"
        )
    if actor_role not in {
        UserRole.SYSTEM_OWNER,
        UserRole.COMPANY_ADMIN,
    }:
        raise PermissionError("No tenés permiso para restablecer contraseñas")
    if not target.active:
        raise ValueError("La cuenta debe estar activa")

    temporary_password = _temporary_password()
    now = datetime.now(timezone.utc)
    target.password_hash = hash_password(temporary_password)
    target.must_change_password = True
    target.password_reset_requested_at = None
    target.token_version += 1
    _revoke_sessions(db, target.id, now)
    record_audit(
        db,
        actor_user_id=actor.id,
        action="PASSWORD_RESET_BY_ADMIN",
        entity_type="USER",
        entity_id=target.id,
        payload={"forced_change": True},
    )
    db.commit()
    db.refresh(target)
    return temporary_password


def change_password(
    db: Session,
    *,
    user: UserV2,
    current_password: str,
    new_password: str,
) -> None:
    if not verify_password(current_password, user.password_hash):
        raise ValueError("La contraseña temporal no es correcta")
    if current_password == new_password:
        raise ValueError("La contraseña nueva debe ser diferente")

    user.password_hash = hash_password(new_password)
    user.must_change_password = False
    user.password_reset_requested_at = None
    record_audit(
        db,
        actor_user_id=user.id,
        action="PASSWORD_CHANGED",
        entity_type="USER",
        entity_id=user.id,
        payload={"required_change": True},
    )
    db.commit()
    db.refresh(user)


def _temporary_password() -> str:
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789"
    body = "".join(secrets.choice(alphabet) for _ in range(12))
    return f"Mt!{body}7"


def _revoke_sessions(db: Session, user_id: int, now: datetime) -> None:
    (
        db.query(RefreshSessionV2)
        .filter(
            RefreshSessionV2.user_id == user_id,
            RefreshSessionV2.revoked_at.is_(None),
        )
        .update({RefreshSessionV2.revoked_at: now}, synchronize_session=False)
    )
