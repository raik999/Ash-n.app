from __future__ import annotations

from sqlalchemy.orm import Session

from entities.user import User
from services import auth_service, password_reset_service
from validations.auth_validation import (
    ForgotPasswordRequest,
    LoginRequest,
    MessageResponse,
    RegisterRequest,
    TokenResponse,
)
from validations.user_validation import UserResponse

def register(db: Session, payload: RegisterRequest) -> TokenResponse:
    return auth_service.register(db, payload)

def login(db: Session, payload: LoginRequest) -> TokenResponse:
    return auth_service.login(db, payload.identifier, payload.password)

def forgot_password(db: Session, payload: ForgotPasswordRequest) -> MessageResponse:
    correo = password_reset_service.recuperar_contrasena(db, payload.email)
    return MessageResponse(
        detail=f"Te enviamos una contraseña provisional a {correo}"
    )

def get_me(current_user: User) -> UserResponse:
    return UserResponse.model_validate(current_user)
