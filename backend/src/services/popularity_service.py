from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime, timezone
from itertools import combinations

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from entities.popularity import PopularityAward, TagPairScore, TagScore, TagVisit
from entities.post import Post
from entities.user import User

PUNTOS_LIKE = 3

PUNTOS_AGRADO = 2

PUNTOS_VISITA = 1

ORIGEN_LIKE = "like"
ORIGEN_AGRADO = "agrado"

def parejas(tag_ids: Iterable[int]) -> list[tuple[int, int]]:
    unicos = sorted(set(tag_ids))
    return list(combinations(unicos, 2))

def _primera_vez(db: Session, user_id: int, origen: str, ref_id: int) -> bool:
    consulta = (
        insert(PopularityAward)
        .values(user_id=user_id, source=origen, ref_id=ref_id)
        .on_conflict_do_nothing()
        .returning(PopularityAward.user_id)
    )
    return db.execute(consulta).first() is not None

def _sumar(
    db: Session,
    user_id: int,
    tag_ids: Iterable[int],
    puntos: int,
    *,
    con_parejas: bool = True,
) -> None:
    unicos = sorted(set(tag_ids))

    for tag_id in unicos:
        consulta = insert(TagScore).values(user_id=user_id, tag_id=tag_id, points=puntos)
        consulta = consulta.on_conflict_do_update(
            index_elements=[TagScore.user_id, TagScore.tag_id],
            set_={
                "points": TagScore.__table__.c.points + puntos,
                "updated_at": func.now(),
            },
        )
        db.execute(consulta)

    if not con_parejas:
        return

    for tag_a, tag_b in parejas(unicos):
        consulta = insert(TagPairScore).values(
            user_id=user_id, tag_a_id=tag_a, tag_b_id=tag_b, points=puntos
        )
        consulta = consulta.on_conflict_do_update(
            index_elements=[
                TagPairScore.user_id,
                TagPairScore.tag_a_id,
                TagPairScore.tag_b_id,
            ],
            set_={
                "points": TagPairScore.__table__.c.points + puntos,
                "updated_at": func.now(),
            },
        )
        db.execute(consulta)

def registrar_like(db: Session, user: User, post: Post) -> bool:
    if post.user_id == user.id:
        return False

    if not _primera_vez(db, user.id, ORIGEN_LIKE, post.id):
        db.commit()
        return False

    _sumar(db, user.id, [tag.id for tag in post.tags], PUNTOS_LIKE)
    db.commit()
    return True

def registrar_agrado(db: Session, user: User, objetivo: User) -> bool:
    if not _primera_vez(db, user.id, ORIGEN_AGRADO, objetivo.id):
        db.commit()
        return False

    _sumar(db, user.id, [tag.id for tag in objetivo.tags], PUNTOS_AGRADO)
    db.commit()
    return True

def registrar_visita(db: Session, user: User, tag_id: int) -> bool:
    hoy = datetime.now(timezone.utc).date()

    consulta = (
        insert(TagVisit)
        .values(user_id=user.id, tag_id=tag_id, visited_on=hoy)
        .on_conflict_do_nothing()
        .returning(TagVisit.user_id)
    )
    es_nueva = db.execute(consulta).first() is not None

    if es_nueva:
        _sumar(db, user.id, [tag_id], PUNTOS_VISITA, con_parejas=False)

    db.commit()
    return es_nueva

def puntos_por_tag(db: Session, user: User) -> dict[int, int]:
    filas = db.execute(
        select(TagScore.tag_id, TagScore.points).where(TagScore.user_id == user.id)
    ).all()
    return {tag_id: puntos for tag_id, puntos in filas}

def puntos_por_pareja(db: Session, user: User) -> dict[tuple[int, int], int]:
    filas = db.execute(
        select(TagPairScore.tag_a_id, TagPairScore.tag_b_id, TagPairScore.points).where(
            TagPairScore.user_id == user.id
        )
    ).all()
    return {(tag_a, tag_b): puntos for tag_a, tag_b, puntos in filas}
