from __future__ import annotations
from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field, computed_field, field_validator
from entities.post import MAX_TAGS_PER_POST
from entities.post_comment import MAX_COMMENT_LENGTH
from validations.user_validation import TagResponse, UserSummaryResponse

class PostFileResponse(BaseModel):
    id: int
    kind: str
    url: str
    position: int

    @computed_field
    @property
    def thumb_url(self) -> str | None:
        from services.storage_service import url_de_miniatura

        return url_de_miniatura(self.url)

    @computed_field
    @property
    def aspect_ratio(self) -> float | None:
        from services.storage_service import proporcion_de_imagen

        if self.kind == "image":
            return proporcion_de_imagen(self.url)
        if self.kind == "video":
            return proporcion_de_imagen(self.thumb_url)
        return None

    model_config = ConfigDict(from_attributes=True)

class PostResponse(BaseModel):
    id: int
    title: str | None = None
    description: str | None = None
    created_at: datetime | None = None

    author: UserSummaryResponse

    files: list[PostFileResponse] = Field(default_factory=list)
    tags: list[TagResponse] = Field(default_factory=list)

    likes_count: int = 0
    comments_count: int = 0

    liked_by_me: bool = False

    can_edit: bool = False

    can_delete: bool = False

    is_private: bool = False

    model_config = ConfigDict(from_attributes=True)

class PostSummaryResponse(BaseModel):
    id: int
    title: str | None = None
    description: str | None = None
    preview: PostFileResponse | None = None
    files_count: int = 0
    likes_count: int = 0
    comments_count: int = 0

    is_private: bool = False

    published: bool = True

    model_config = ConfigDict(from_attributes=True)

class CommentResponse(BaseModel):
    id: int
    text: str
    created_at: datetime | None = None
    author: UserSummaryResponse

    can_delete: bool = False

    is_private: bool = False

    model_config = ConfigDict(from_attributes=True)

class LikeResponse(BaseModel):
    likes_count: int
    liked_by_me: bool

class CreatePostRequest(BaseModel):
    title: str | None = Field(default=None, max_length=120)
    description: str | None = None
    tag_ids: list[int] | None = None

    @field_validator("title", "description")
    @classmethod
    def clean_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None

    @field_validator("tag_ids")
    @classmethod
    def validate_tag_ids(cls, value: list[int] | None) -> list[int] | None:
        if value is None:
            return None
        unique = list(dict.fromkeys(value))
        if len(unique) > MAX_TAGS_PER_POST:
            raise ValueError(f"Puedes elegir como maximo {MAX_TAGS_PER_POST} especialidades")
        return unique

class PrivacyRequest(BaseModel):
    is_private: bool

class UpdatePostRequest(CreatePostRequest):
    pass

class CreateCommentRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=MAX_COMMENT_LENGTH)

    @field_validator("text")
    @classmethod
    def clean_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("El comentario no puede estar vacio")
        return value
