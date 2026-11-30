from __future__ import annotations

from pydantic import BaseModel, Field

from validations.post_validation import PostSummaryResponse
from validations.user_validation import TagResponse, UserSummaryResponse

class FeedPostResponse(PostSummaryResponse):
    author: UserSummaryResponse
    tags: list[TagResponse] = Field(default_factory=list)

    ya_vista: bool = False

class FeedResponse(BaseModel):
    items: list[FeedPostResponse] = Field(default_factory=list)

    al_dia: bool = False

class TagFeedResponse(FeedResponse):
    tag: TagResponse

class InteresResponse(BaseModel):
    tag: TagResponse
    puntos: int

class AgradoResponse(BaseModel):
    username: str
    de_tu_agrado: bool
