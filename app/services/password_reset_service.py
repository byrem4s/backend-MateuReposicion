from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
import secrets
import smtplib

import httpx
from sqlalchemy.orm import Session

from app.core.security import hash_password, hash_token
from app.core.v2_config import get_app_config
from app.db.models.v2_model import (
    PasswordResetTokenV2,
    RefreshSessionV2,
    UserV2,
)
from app.services.auth_service import normalize_email


GENERIC_MESSAGE = (
    "Si el correo corresponde a un usuario activo, vas a recibir "
    "las instrucciones para restablecer la contraseña."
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
    if user is None:
        return {"message": GENERIC_MESSAGE, "reset_token": None}

    now = datetime.now(timezone.utc)
    (
        db.query(PasswordResetTokenV2)
        .filter(
            PasswordResetTokenV2.user_id == user.id,
            PasswordResetTokenV2.used_at.is_(None),
        )
        .update({PasswordResetTokenV2.used_at: now}, synchronize_session=False)
    )
    token = secrets.token_urlsafe(36)
    config = get_app_config()
    db.add(
        PasswordResetTokenV2(
            user_id=user.id,
            token_hash=hash_token(token),
            expires_at=now + timedelta(minutes=config.password_reset_minutes),
        )
    )
    db.commit()

    if config.resend_api_key and config.resend_from:
        _send_reset_email_resend(user.email, token)
    elif config.smtp_host and config.smtp_from:
        _send_reset_email_smtp(user.email, token)

    return {
        "message": GENERIC_MESSAGE,
        "reset_token": token if config.password_reset_debug else None,
    }


def reset_password(
    db: Session,
    *,
    token: str,
    new_password: str,
) -> None:
    now = datetime.now(timezone.utc)
    row = (
        db.query(PasswordResetTokenV2)
        .filter(
            PasswordResetTokenV2.token_hash == hash_token(token),
            PasswordResetTokenV2.used_at.is_(None),
            PasswordResetTokenV2.expires_at > now,
        )
        .first()
    )
    if row is None:
        raise ValueError("El código es inválido o venció")
    user = db.get(UserV2, row.user_id)
    if user is None or not user.active:
        raise ValueError("El usuario ya no está activo")
    user.password_hash = hash_password(new_password)
    user.token_version += 1
    row.used_at = now
    (
        db.query(RefreshSessionV2)
        .filter(
            RefreshSessionV2.user_id == user.id,
            RefreshSessionV2.revoked_at.is_(None),
        )
        .update({RefreshSessionV2.revoked_at: now}, synchronize_session=False)
    )
    db.commit()


def _send_reset_email_resend(destination: str, token: str) -> None:
    config = get_app_config()
    response = httpx.post(
        "https://api.resend.com/emails",
        headers={
            "Authorization": f"Bearer {config.resend_api_key}",
            "Content-Type": "application/json",
            "Idempotency-Key": f"password-reset-{hash_token(token)[:32]}",
        },
        json={
            "from": config.resend_from,
            "to": [destination],
            "subject": "Recuperación de contraseña de MATEU",
            "text": (
                "Usá este código en la app MATEU para crear una "
                "contraseña nueva:\n\n"
                f"{token}\n\n"
                f"El código vence en {config.password_reset_minutes} minutos."
            ),
        },
        timeout=15,
    )
    response.raise_for_status()


def _send_reset_email_smtp(destination: str, token: str) -> None:
    config = get_app_config()
    message = EmailMessage()
    message["Subject"] = "Recuperación de contraseña de MATEU"
    message["From"] = config.smtp_from
    message["To"] = destination
    message.set_content(
        "Usá este código en la app MATEU para crear una contraseña nueva:\n\n"
        f"{token}\n\n"
        f"El código vence en {config.password_reset_minutes} minutos."
    )
    with smtplib.SMTP(config.smtp_host, config.smtp_port, timeout=15) as server:
        if config.smtp_use_tls:
            server.starttls()
        if config.smtp_username and config.smtp_password:
            server.login(config.smtp_username, config.smtp_password)
        server.send_message(message)
