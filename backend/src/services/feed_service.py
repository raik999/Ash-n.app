from __future__ import annotations

import math

from collections.abc import Iterable
from datetime import datetime, timezone
from typing import TypeVar
from sqlalchemy import and_, func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session
from entities.post import Post
from entities.seen_post import SeenPost
from entities.tag import Tag
from entities.user import User
from middleware.error_middleware import NotFoundError
from services import affinity_service, popularity_service
from services.popularity_service import parejas

TAMANO_PAGINA = 12
CADA_CUANTAS_EXPLORAR = 4
MAX_CANDIDATAS = 400
PESO_PAREJA = 0.5
PESO_AUTOR = 0.5
BONO_AGRADO = 10.0
T = TypeVar("T")

def pesos_relativos(puntos: dict[int, int], total_tags: int) -> dict[int, float]:
    if not puntos or total_tags <= 0:
        return {}

    promedio = sum(puntos.values()) / total_tags

    return {
        tag_id: valor - promedio
        for tag_id, valor in puntos.items()
        if valor - promedio > 0
    }

def puntaje(
    tags_publicacion: Iterable[int],
    tags_autor: Iterable[int],
    autor_es_de_agrado: bool,
    pesos: dict[int, float],
    pesos_parejas: dict[tuple[int, int], int],
) -> float:
    propios = set(tags_publicacion)

    por_tags = sum(pesos.get(tag_id, 0.0) for tag_id in propios)
    por_parejas = PESO_PAREJA * sum(
        pesos_parejas.get(pareja, 0) for pareja in parejas(propios)
    )

    total = por_tags + por_parejas
    if propios:
        total /= math.sqrt(len(propios))

    total += PESO_AUTOR * sum(pesos.get(tag_id, 0.0) for tag_id in set(tags_autor))

    if autor_es_de_agrado:
        total += BONO_AGRADO

    return total

def intercalar(
    afines: list[T],
    exploracion: list[T],
    cantidad: int,
    cada: int = CADA_CUANTAS_EXPLORAR,
) -> list[T]:
    resultado: list[T] = []
    i = j = 0

    while len(resultado) < cantidad and (i < len(afines) or j < len(exploracion)):
        toca_explorar = (len(resultado) + 1) % cada == 0
        quedan_afines = i < len(afines)
        quedan_exploracion = j < len(exploracion)

        if (toca_explorar and quedan_exploracion) or not quedan_afines:
            resultado.append(exploracion[j])
            j += 1
        else:
            resultado.append(afines[i])
            i += 1

    return resultado

def _visibles_para(user: User, tag_id: int | None):
    ahora = datetime.now(timezone.utc)

    consulta = (
        select(Post)
        .join(User, Post.user_id == User.id)
        .where(
            Post.published.is_(True),
            Post.is_private.is_(False),
            Post.user_id != user.id,
            or_(User.banned_until.is_(None), User.banned_until <= ahora),
        )
    )

    if tag_id is not None:
        consulta = consulta.where(Post.tags.any(Tag.id == tag_id))

    return consulta

def _marcar_vistas(db: Session, user: User, post_ids: list[int]) -> None:
    if not post_ids:
        return

    consulta = insert(SeenPost).values(
        [{"user_id": user.id, "post_id": post_id} for post_id in post_ids]
    )
    consulta = consulta.on_conflict_do_update(
        index_elements=[SeenPost.user_id, SeenPost.post_id],
        set_={"seen_at": func.now()},
    )
    db.execute(consulta)
    db.commit()

def armar_pagina(
    db: Session,
    user: User,
    *,
    tag_id: int | None = None,
    cantidad: int = TAMANO_PAGINA,
) -> list[tuple[Post, bool]]:
    ya_vistas = select(SeenPost.post_id).where(SeenPost.user_id == user.id)

    nuevas = list(
        db.scalars(
            _visibles_para(user, tag_id)
            .where(Post.id.not_in(ya_vistas))
            .order_by(Post.id.desc())
            .limit(MAX_CANDIDATAS)
        ).all()
    )

    total_tags = db.scalar(select(func.count()).select_from(Tag)) or 0
    pesos = pesos_relativos(popularity_service.puntos_por_tag(db, user), total_tags)
    pesos_parejas = popularity_service.puntos_por_pareja(db, user)
    de_agrado = affinity_service.ids_de_agrado(db, user)

    afines: list[tuple[float, Post]] = []
    exploracion: list[Post] = []

    for post in nuevas:
        valor = puntaje(
            [tag.id for tag in post.tags],
            [tag.id for tag in post.author.tags],
            post.user_id in de_agrado,
            pesos,
            pesos_parejas,
        )
        if valor > 0:
            afines.append((valor, post))
        else:
            exploracion.append(post)

    afines.sort(key=lambda par: (-par[0], -par[1].id))

    elegidas = intercalar([post for _, post in afines], exploracion, cantidad)
    pagina: list[tuple[Post, bool]] = [(post, False) for post in elegidas]

    faltan = cantidad - len(pagina)
    if faltan > 0:
        repetidas = db.scalars(
            _visibles_para(user, tag_id)
            .join(
                SeenPost,
                and_(SeenPost.post_id == Post.id, SeenPost.user_id == user.id),
            )
            .order_by(SeenPost.seen_at.asc(), Post.id.desc())
            .limit(faltan)
        ).all()
        pagina.extend((post, True) for post in repetidas)

    _marcar_vistas(db, user, [post.id for post, _ in pagina])
    return pagina

def pagina_de_inicio(
    db: Session, user: User, cantidad: int = TAMANO_PAGINA
) -> list[tuple[Post, bool]]:
    return armar_pagina(db, user, cantidad=cantidad)

def pagina_de_tag(
    db: Session, user: User, tag_id: int, cantidad: int = TAMANO_PAGINA
) -> tuple[Tag, list[tuple[Post, bool]]]:
    tag = db.get(Tag, tag_id)
    if tag is None:
        raise NotFoundError("Esa especialidad no existe")

    popularity_service.registrar_visita(db, user, tag.id)

    return tag, armar_pagina(db, user, tag_id=tag.id, cantidad=cantidad)

def mis_intereses(db: Session, user: User) -> list[tuple[Tag, int]]:
    puntos = popularity_service.puntos_por_tag(db, user)
    if not puntos:
        return []

    tags = db.scalars(select(Tag).where(Tag.id.in_(list(puntos)))).all()
    return sorted(
        ((tag, puntos[tag.id]) for tag in tags),
        key=lambda par: (-par[1], par[0].name),
    )
