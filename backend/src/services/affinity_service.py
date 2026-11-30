from __future__ import annotations

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from entities.user import User
from entities.user_affinity import UserAffinity
from middleware.error_middleware import NotFoundError, ValidationError
from services import popularity_service, user_service

def _buscar_objetivo(db: Session, user: User, username: str) -> User:
    objetivo = user_service.get_user_by_username(db, username.strip().lower())

    if objetivo is None:
        raise NotFoundError("Ese usuario no existe")

    if objetivo.id == user.id:
        raise ValidationError("No puedes marcarte a ti mismo como usuario de tu agrado")

    return objetivo

def es_de_tu_agrado(db: Session, user: User, objetivo_id: int) -> bool:
    return db.get(UserAffinity, (user.id, objetivo_id)) is not None

def marcar(db: Session, user: User, username: str) -> User:
    objetivo = _buscar_objetivo(db, user, username)

    db.execute(
        insert(UserAffinity)
        .values(user_id=user.id, target_id=objetivo.id)
        .on_conflict_do_nothing()
    )
    db.commit()

    popularity_service.registrar_agrado(db, user, objetivo)

    return objetivo

def desmarcar(db: Session, user: User, username: str) -> User:
    objetivo = _buscar_objetivo(db, user, username)

    db.execute(
        delete(UserAffinity).where(
            UserAffinity.user_id == user.id,
            UserAffinity.target_id == objetivo.id,
        )
    )
    db.commit()

    return objetivo

def estado(db: Session, user: User, username: str) -> bool:
    objetivo = _buscar_objetivo(db, user, username)
    return es_de_tu_agrado(db, user, objetivo.id)

def listar(db: Session, user: User) -> list[User]:
    filas = db.scalars(
        select(UserAffinity)
        .where(UserAffinity.user_id == user.id)
        .order_by(UserAffinity.created_at.desc())
    ).all()
    return [fila.target for fila in filas]

def ids_de_agrado(db: Session, user: User) -> set[int]:
    return set(
        db.scalars(
            select(UserAffinity.target_id).where(UserAffinity.user_id == user.id)
        ).all()
    )
