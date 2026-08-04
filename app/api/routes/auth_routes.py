from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, get_db
from app.api.schemas.auth_schema import (
    ChangePasswordSchema,
    LoginSchema,
    LogoutSchema,
    RefreshSchema,
    TokenPairSchema,
    UserSchema,
)
from app.api.schemas.auth_schema import (
    ForgotPasswordResponseSchema,
    ForgotPasswordSchema,
    PasswordResetResultSchema,
)
from app.services.password_reset_service import (
    change_password,
    request_password_reset,
)
from app.core.security import TokenError
from app.db.models.v2_model import UserV2
from app.services.auth_service import (
    authenticate_user,
    issue_token_pair,
    revoke_refresh_token,
    rotate_refresh_token,
    serialize_user,
)


router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/login", response_model=TokenPairSchema)
def login(
    payload: LoginSchema,
    db: Session = Depends(get_db),
):
    user = authenticate_user(
        db,
        email=payload.email,
        password=payload.password,
    )
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Correo o contraseña incorrectos",
        )
    return issue_token_pair(db, user)


@router.post("/refresh", response_model=TokenPairSchema)
def refresh(
    payload: RefreshSchema,
    db: Session = Depends(get_db),
):
    try:
        return rotate_refresh_token(db, payload.refresh_token)
    except TokenError as error:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(error),
        ) from error


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    payload: LogoutSchema,
    db: Session = Depends(get_db),
):
    revoke_refresh_token(db, payload.refresh_token)


@router.get("/me", response_model=UserSchema)
def me(user: UserV2 = Depends(get_current_user)):
    return serialize_user(user)


@router.post("/forgot-password", response_model=ForgotPasswordResponseSchema)
def forgot_password(
    payload: ForgotPasswordSchema,
    db: Session = Depends(get_db),
):
    return request_password_reset(db, email=payload.email)


@router.post("/change-password", response_model=PasswordResetResultSchema)
def change_required_password(
    payload: ChangePasswordSchema,
    user: UserV2 = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        change_password(
            db,
            user=user,
            current_password=payload.current_password,
            new_password=payload.new_password,
        )
        return {"message": "Contraseña actualizada correctamente."}
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
