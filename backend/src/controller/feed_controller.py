from __future__ import annotations

from sqlalchemy.orm import Session

from entities.post import Post
from entities.user import User
from services import feed_service, post_service
from validations.feed_validation import (
    FeedPostResponse,
    FeedResponse,
    InteresResponse,
    TagFeedResponse,
)
from validations.post_validation import PostFileResponse
from validations.user_validation import TagResponse, UserSummaryResponse

def _items(db: Session, pagina: list[tuple[Post, bool]]) -> list[FeedPostResponse]:
    conteos = post_service.counts_for(db, [post.id for post, _ in pagina])

    items: list[FeedPostResponse] = []
    for post, ya_vista in pagina:
        likes, comentarios = conteos.get(post.id, (0, 0))
        items.append(
            FeedPostResponse(
                id=post.id,
                title=post.title,
                description=post.description,
                preview=PostFileResponse.model_validate(post.files[0]) if post.files else None,
                files_count=len(post.files),
                likes_count=likes,
                comments_count=comentarios,
                is_private=post.is_private,
                published=post.published,
                author=UserSummaryResponse.model_validate(post.author),
                tags=[TagResponse.model_validate(tag) for tag in post.tags],
                ya_vista=ya_vista,
            )
        )
    return items

def home(db: Session, user: User, limit: int) -> FeedResponse:
    pagina = feed_service.pagina_de_inicio(db, user, limit)
    items = _items(db, pagina)
    return FeedResponse(items=items, al_dia=any(item.ya_vista for item in items))

def por_tag(db: Session, user: User, tag_id: int, limit: int) -> TagFeedResponse:
    tag, pagina = feed_service.pagina_de_tag(db, user, tag_id, limit)
    items = _items(db, pagina)
    return TagFeedResponse(
        tag=TagResponse.model_validate(tag),
        items=items,
        al_dia=any(item.ya_vista for item in items),
    )

def intereses(db: Session, user: User) -> list[InteresResponse]:
    return [
        InteresResponse(tag=TagResponse.model_validate(tag), puntos=puntos)
        for tag, puntos in feed_service.mis_intereses(db, user)
    ]
