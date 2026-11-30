from __future__ import annotations

from datetime import date

from sqlalchemy import CheckConstraint, Date, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from entities.base import Base, TimestampMixin

class TagScore(Base, TimestampMixin):
    __tablename__ = "tag_scores"

    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    )

    tag_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("tags.id", ondelete="CASCADE"),
        primary_key=True,
    )

    points: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    def __repr__(self) -> str:
        return f"<TagScore user={self.user_id} tag={self.tag_id} pts={self.points}>"

class TagPairScore(Base, TimestampMixin):
    __tablename__ = "tag_pair_scores"

    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    )

    tag_a_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("tags.id", ondelete="CASCADE"),
        primary_key=True,
    )

    tag_b_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("tags.id", ondelete="CASCADE"),
        primary_key=True,
    )

    points: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    __table_args__ = (
        CheckConstraint("tag_a_id < tag_b_id", name="ck_tag_pair_scores_orden"),
    )

    def __repr__(self) -> str:
        return (
            f"<TagPairScore user={self.user_id} "
            f"pareja=({self.tag_a_id},{self.tag_b_id}) pts={self.points}>"
        )

class PopularityAward(Base, TimestampMixin):
    __tablename__ = "popularity_awards"

    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    )

    source: Mapped[str] = mapped_column(String(20), primary_key=True)

    ref_id: Mapped[int] = mapped_column(Integer, primary_key=True)

    def __repr__(self) -> str:
        return f"<PopularityAward user={self.user_id} {self.source}={self.ref_id}>"

class TagVisit(Base, TimestampMixin):
    __tablename__ = "tag_visits"

    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    )

    tag_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("tags.id", ondelete="CASCADE"),
        primary_key=True,
    )

    visited_on: Mapped[date] = mapped_column(Date, primary_key=True)

    def __repr__(self) -> str:
        return f"<TagVisit user={self.user_id} tag={self.tag_id} dia={self.visited_on}>"
