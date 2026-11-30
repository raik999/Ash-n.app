from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, ForeignKey, Index, Integer
from sqlalchemy.orm import Mapped, mapped_column, relationship

from entities.base import Base, TimestampMixin

if TYPE_CHECKING:
    from entities.user import User

class UserAffinity(Base, TimestampMixin):
    __tablename__ = "user_affinities"

    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    )

    target_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    )

    user: Mapped[User] = relationship("User", foreign_keys=[user_id], lazy="joined")
    target: Mapped[User] = relationship("User", foreign_keys=[target_id], lazy="joined")

    __table_args__ = (
        CheckConstraint("user_id <> target_id", name="ck_user_affinities_no_propio"),
        Index("ix_user_affinities_target", "target_id"),
    )

    def __repr__(self) -> str:
        return f"<UserAffinity {self.user_id} -> {self.target_id}>"
