from __future__ import annotations

from sqlalchemy.orm import Session

from entities.user import User
from services import affinity_service
from validations.feed_validation import AgradoResponse
from validations.user_validation import UserSummaryResponse

def estado(db: Session, user: User, username: str) -> AgradoResponse:
    return AgradoResponse(
        username=username,
        de_tu_agrado=affinity_service.estado(db, user, username),
    )

def marcar(db: Session, user: User, username: str) -> AgradoResponse:
    objetivo = affinity_service.marcar(db, user, username)
    return AgradoResponse(username=objetivo.username, de_tu_agrado=True)

def desmarcar(db: Session, user: User, username: str) -> AgradoResponse:
    objetivo = affinity_service.desmarcar(db, user, username)
    return AgradoResponse(username=objetivo.username, de_tu_agrado=False)

def listar(db: Session, user: User) -> list[UserSummaryResponse]:
    return [
        UserSummaryResponse.model_validate(persona)
        for persona in affinity_service.listar(db, user)
    ]
