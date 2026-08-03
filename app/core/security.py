import base64
import hashlib
import hmac
import json
import os
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

from app.core.v2_config import get_app_config


class TokenError(ValueError):
    pass


def _b64encode(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def _b64decode(value: str) -> bytes:
    padding = "=" * (-len(value) % 4)
    return base64.urlsafe_b64decode(value + padding)


def hash_password(password: str) -> str:
    if len(password) < 12:
        raise ValueError("La contraseña debe tener al menos 12 caracteres")
    salt = os.urandom(16)
    n = 2**14
    r = 8
    p = 1
    derived = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=n,
        r=r,
        p=p,
        dklen=32,
    )
    return "$".join(
        (
            "scrypt",
            str(n),
            str(r),
            str(p),
            _b64encode(salt),
            _b64encode(derived),
        )
    )


def verify_password(password: str, encoded: str) -> bool:
    try:
        algorithm, n, r, p, salt, expected = encoded.split("$", 5)
        if algorithm != "scrypt":
            return False
        derived = hashlib.scrypt(
            password.encode("utf-8"),
            salt=_b64decode(salt),
            n=int(n),
            r=int(r),
            p=int(p),
            dklen=32,
        )
        return hmac.compare_digest(derived, _b64decode(expected))
    except (TypeError, ValueError):
        return False


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_token(
    *,
    user_id: int,
    role: str,
    token_version: int,
    token_type: str,
    expires_delta: timedelta,
) -> tuple[str, str, datetime]:
    config = get_app_config()
    now = datetime.now(timezone.utc)
    expires_at = now + expires_delta
    jti = secrets.token_urlsafe(24)
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "sub": str(user_id),
        "role": role,
        "ver": token_version,
        "type": token_type,
        "jti": jti,
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
    }
    signing_input = ".".join(
        (
            _b64encode(
                json.dumps(
                    header,
                    separators=(",", ":"),
                    sort_keys=True,
                ).encode("utf-8")
            ),
            _b64encode(
                json.dumps(
                    payload,
                    separators=(",", ":"),
                    sort_keys=True,
                ).encode("utf-8")
            ),
        )
    )
    signature = hmac.new(
        config.auth_secret.encode("utf-8"),
        signing_input.encode("ascii"),
        hashlib.sha256,
    ).digest()
    return f"{signing_input}.{_b64encode(signature)}", jti, expires_at


def decode_token(token: str, expected_type: str | None = None) -> dict[str, Any]:
    try:
        header, payload, signature = token.split(".", 2)
        signing_input = f"{header}.{payload}"
        expected_signature = hmac.new(
            get_app_config().auth_secret.encode("utf-8"),
            signing_input.encode("ascii"),
            hashlib.sha256,
        ).digest()
        if not hmac.compare_digest(
            expected_signature,
            _b64decode(signature),
        ):
            raise TokenError("Firma de token inválida")
        claims = json.loads(_b64decode(payload))
    except (ValueError, TypeError, json.JSONDecodeError) as error:
        if isinstance(error, TokenError):
            raise
        raise TokenError("Token inválido") from error

    if int(claims.get("exp", 0)) <= int(
        datetime.now(timezone.utc).timestamp()
    ):
        raise TokenError("Token vencido")
    if expected_type and claims.get("type") != expected_type:
        raise TokenError("Tipo de token inválido")
    return claims
