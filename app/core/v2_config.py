import os
from dataclasses import dataclass


def _int_env(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except (TypeError, ValueError):
        return default


def _bool_env(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class AppConfig:
    auth_secret: str
    access_token_minutes: int
    refresh_token_days: int
    cors_origins: tuple[str, ...]
    enable_report_scheduler: bool
    password_reset_minutes: int
    password_reset_debug: bool
    resend_api_key: str | None
    resend_from: str | None
    smtp_host: str | None
    smtp_port: int
    smtp_username: str | None
    smtp_password: str | None
    smtp_from: str | None
    smtp_use_tls: bool


def get_app_config() -> AppConfig:
    origins = tuple(
        origin.strip()
        for origin in os.getenv(
            "CORS_ORIGINS",
            "http://localhost:3000",
        ).split(",")
        if origin.strip()
    )
    return AppConfig(
        auth_secret=os.getenv(
            "AUTH_SECRET",
            "development-only-secret-change-before-production",
        ),
        access_token_minutes=max(_int_env("ACCESS_TOKEN_MINUTES", 30), 5),
        refresh_token_days=max(_int_env("REFRESH_TOKEN_DAYS", 30), 1),
        cors_origins=origins,
        enable_report_scheduler=_bool_env(
            "ENABLE_REPORT_SCHEDULER",
            False,
        ),
        password_reset_minutes=max(_int_env("PASSWORD_RESET_MINUTES", 20), 5),
        password_reset_debug=_bool_env("PASSWORD_RESET_DEBUG", False),
        resend_api_key=os.getenv("RESEND_API_KEY") or None,
        resend_from=os.getenv("RESEND_FROM") or None,
        smtp_host=os.getenv("SMTP_HOST") or None,
        smtp_port=max(_int_env("SMTP_PORT", 587), 1),
        smtp_username=os.getenv("SMTP_USERNAME") or None,
        smtp_password=os.getenv("SMTP_PASSWORD") or None,
        smtp_from=os.getenv("SMTP_FROM") or None,
        smtp_use_tls=_bool_env("SMTP_USE_TLS", True),
    )
