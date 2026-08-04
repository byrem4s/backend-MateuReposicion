from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class LoginSchema(BaseModel):
    email: str
    password: str


class RefreshSchema(BaseModel):
    refresh_token: str


class LogoutSchema(BaseModel):
    refresh_token: str


class UserSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    first_name: str
    last_name: str
    role: str
    branch_id: int | None
    active: bool
    protected: bool
    must_change_password: bool
    password_reset_requested_at: datetime | None
    created_at: datetime


class TokenPairSchema(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str
    access_expires_at: datetime
    user: UserSchema


class UserCreateSchema(BaseModel):
    email: str
    password: str = Field(min_length=12, max_length=128)
    first_name: str = Field(min_length=1, max_length=120)
    last_name: str = Field(min_length=1, max_length=120)
    role: str
    branch_id: int | None = None


class UserActiveSchema(BaseModel):
    active: bool


class ForgotPasswordSchema(BaseModel):
    email: str = Field(min_length=3, max_length=255)


class ForgotPasswordResponseSchema(BaseModel):
    message: str
    reset_token: str | None = None


class ResetPasswordSchema(BaseModel):
    token: str = Field(min_length=20, max_length=500)
    new_password: str = Field(min_length=12, max_length=200)


class PasswordResetResultSchema(BaseModel):
    message: str


class ChangePasswordSchema(BaseModel):
    current_password: str = Field(min_length=12, max_length=200)
    new_password: str = Field(min_length=12, max_length=200)


class AdminPasswordResetResponseSchema(BaseModel):
    message: str
    temporary_password: str
    user: UserSchema
