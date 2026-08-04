from fastapi import Request
from fastapi.responses import JSONResponse

from app.core.authorization import UserRole
from app.core.security import TokenError
from app.db.database import SessionLocal
from app.services.auth_service import get_user_from_access_token


PUBLIC_PATHS = {
    "/",
    "/health",
    "/health/ready",
    "/system/health",
    "/openapi.json",
    "/auth/login",
    "/auth/refresh",
    "/auth/logout",
    "/auth/forgot-password",
}

PUBLIC_PREFIXES = (
    "/docs",
    "/redoc",
)


async def authentication_middleware(
    request: Request,
    call_next,
):
    path = request.url.path
    normalized_path = path.rstrip("/") or "/"
    if (
        request.method == "OPTIONS"
        or normalized_path in PUBLIC_PATHS
        or any(path.startswith(prefix) for prefix in PUBLIC_PREFIXES)
    ):
        return await call_next(request)

    authorization = request.headers.get("Authorization", "")
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        return JSONResponse(
            status_code=401,
            content={"detail": "Autenticación requerida"},
            headers={"WWW-Authenticate": "Bearer"},
        )

    db = SessionLocal()
    try:
        user = get_user_from_access_token(db, token)
        request.state.current_user_id = user.id
        request.state.current_user_role = user.role
        request.state.must_change_password = user.must_change_password
    except TokenError as error:
        return JSONResponse(
            status_code=401,
            content={"detail": str(error)},
            headers={"WWW-Authenticate": "Bearer"},
        )
    finally:
        db.close()

    if (
        request.state.must_change_password
        and normalized_path
        not in {"/auth/me", "/auth/change-password", "/auth/logout"}
    ):
        return JSONResponse(
            status_code=403,
            content={
                "detail": "Debés cambiar la contraseña temporal para continuar"
            },
        )

    if (
        not path.startswith("/v2/")
        and not path.startswith("/auth/")
        and request.state.current_user_role
        not in {
            UserRole.SYSTEM_OWNER.value,
            UserRole.COMPANY_ADMIN.value,
        }
    ):
        return JSONResponse(
            status_code=403,
            content={
                "detail": (
                    "Este endpoint legado está restringido a administradores. "
                    "Usá los endpoints V2 asignados a tu rol."
                )
            },
        )
    return await call_next(request)
