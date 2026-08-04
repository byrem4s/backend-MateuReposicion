from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.core.authorization import UserRole
from app.core.security import (
    TokenError,
    create_token,
    decode_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.core.v2_config import get_app_config
from app.db.models.v2_model import RefreshSessionV2, UserV2
from app.services.audit_service import record_audit


def normalize_email(value: str) -> str:
    return value.strip().lower()


def authenticate_user(
    db: Session,
    *,
    email: str,
    password: str,
) -> UserV2 | None:
    user = (
        db.query(UserV2)
        .filter(UserV2.email == normalize_email(email))
        .first()
    )
    if user is None or not user.active:
        return None
    if not verify_password(password, user.password_hash):
        return None
    return user


def issue_token_pair(
    db: Session,
    user: UserV2,
) -> dict:
    config = get_app_config()
    access_token, _, access_expires_at = create_token(
        user_id=user.id,
        role=user.role,
        token_version=user.token_version,
        token_type="access",
        expires_delta=timedelta(
            minutes=config.access_token_minutes,
        ),
    )
    refresh_token, refresh_jti, refresh_expires_at = create_token(
        user_id=user.id,
        role=user.role,
        token_version=user.token_version,
        token_type="refresh",
        expires_delta=timedelta(
            days=config.refresh_token_days,
        ),
    )
    db.add(
        RefreshSessionV2(
            jti=refresh_jti,
            user_id=user.id,
            token_hash=hash_token(refresh_token),
            expires_at=refresh_expires_at,
        )
    )
    record_audit(
        db,
        actor_user_id=user.id,
        action="AUTH_LOGIN",
        entity_type="USER",
        entity_id=user.id,
    )
    db.commit()
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "access_expires_at": access_expires_at,
        "user": serialize_user(user),
    }


def rotate_refresh_token(
    db: Session,
    refresh_token: str,
) -> dict:
    claims = decode_token(refresh_token, expected_type="refresh")
    session = (
        db.query(RefreshSessionV2)
        .filter(RefreshSessionV2.jti == claims["jti"])
        .first()
    )
    if (
        session is None
        or session.revoked_at is not None
        or not _is_future(session.expires_at)
        or session.token_hash != hash_token(refresh_token)
    ):
        raise TokenError("Sesión de actualización inválida")
    user = db.get(UserV2, int(claims["sub"]))
    if user is None or not user.active:
        raise TokenError("Usuario inactivo")
    if user.token_version != int(claims.get("ver", 0)):
        raise TokenError("La sesión fue invalidada")
    session.revoked_at = datetime.now(timezone.utc)
    db.flush()
    return issue_token_pair(db, user)


def revoke_refresh_token(
    db: Session,
    refresh_token: str,
) -> None:
    try:
        claims = decode_token(refresh_token, expected_type="refresh")
    except TokenError:
        return
    session = (
        db.query(RefreshSessionV2)
        .filter(RefreshSessionV2.jti == claims.get("jti"))
        .first()
    )
    if session is not None and session.revoked_at is None:
        session.revoked_at = datetime.now(timezone.utc)
        record_audit(
            db,
            actor_user_id=session.user_id,
            action="AUTH_LOGOUT",
            entity_type="USER",
            entity_id=session.user_id,
        )
        db.commit()


def get_user_from_access_token(
    db: Session,
    token: str,
) -> UserV2:
    claims = decode_token(token, expected_type="access")
    user = db.get(UserV2, int(claims["sub"]))
    if user is None or not user.active:
        raise TokenError("Usuario inactivo o inexistente")
    if user.role != claims.get("role"):
        raise TokenError("El rol del usuario cambió; iniciá sesión nuevamente")
    if user.token_version != int(claims.get("ver", 0)):
        raise TokenError("La sesión fue invalidada; iniciá sesión nuevamente")
    return user


def create_user(
    db: Session,
    *,
    actor: UserV2,
    email: str,
    password: str,
    first_name: str,
    last_name: str,
    role: str,
    branch_id: int | None,
) -> UserV2:
    target_role = UserRole(role)
    actor_role = UserRole(actor.role)
    if target_role == UserRole.SYSTEM_OWNER:
        raise PermissionError("No se puede crear otro propietario del sistema")
    if actor_role == UserRole.COMPANY_ADMIN:
        if target_role not in {
            UserRole.BRANCH_MANAGER,
            UserRole.WAREHOUSE,
        }:
            raise PermissionError(
                "Los jefes de empresa solo pueden crear encargados de "
                "sucursal o usuarios de depósito"
            )
    elif actor_role != UserRole.SYSTEM_OWNER:
        raise PermissionError("No tenés permiso para crear usuarios")

    if target_role == UserRole.BRANCH_MANAGER and branch_id is None:
        raise ValueError("El encargado debe tener una sucursal asignada")
    if target_role != UserRole.BRANCH_MANAGER:
        branch_id = None

    normalized = normalize_email(email)
    if db.query(UserV2).filter(UserV2.email == normalized).first():
        raise ValueError("Ya existe un usuario con ese correo")

    user = UserV2(
        email=normalized,
        password_hash=hash_password(password),
        first_name=first_name.strip(),
        last_name=last_name.strip(),
        role=target_role.value,
        branch_id=branch_id,
        active=True,
        protected=False,
        created_by_id=actor.id,
    )
    db.add(user)
    db.flush()
    record_audit(
        db,
        actor_user_id=actor.id,
        action="USER_CREATED",
        entity_type="USER",
        entity_id=user.id,
        payload={
            "email": user.email,
            "role": user.role,
            "branch_id": user.branch_id,
        },
    )
    db.commit()
    db.refresh(user)
    return user


def set_user_active(
    db: Session,
    *,
    actor: UserV2,
    target: UserV2,
    active: bool,
) -> UserV2:
    actor_role = UserRole(actor.role)
    target_role = UserRole(target.role)
    if target.protected or target_role == UserRole.SYSTEM_OWNER:
        raise PermissionError("El propietario del sistema está protegido")
    if actor_role == UserRole.COMPANY_ADMIN and target_role in {
        UserRole.COMPANY_ADMIN,
        UserRole.SYSTEM_OWNER,
    }:
        raise PermissionError(
            "Un jefe no puede modificar a otros jefes ni al administrador"
        )
    if actor_role not in {
        UserRole.SYSTEM_OWNER,
        UserRole.COMPANY_ADMIN,
    }:
        raise PermissionError("No tenés permiso para modificar usuarios")

    target.active = active
    target.token_version += 1
    db.query(RefreshSessionV2).filter(
        RefreshSessionV2.user_id == target.id,
        RefreshSessionV2.revoked_at.is_(None),
    ).update(
        {"revoked_at": datetime.now(timezone.utc)},
        synchronize_session=False,
    )
    record_audit(
        db,
        actor_user_id=actor.id,
        action="USER_ACTIVATED" if active else "USER_DEACTIVATED",
        entity_type="USER",
        entity_id=target.id,
    )
    db.commit()
    db.refresh(target)
    return target


def serialize_user(user: UserV2) -> dict:
    return {
        "id": user.id,
        "email": user.email,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "role": user.role,
        "branch_id": user.branch_id,
        "active": user.active,
        "protected": user.protected,
        "must_change_password": user.must_change_password,
        "password_reset_requested_at": user.password_reset_requested_at,
        "created_at": user.created_at,
    }


def _is_future(value: datetime) -> bool:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value > datetime.now(timezone.utc)
