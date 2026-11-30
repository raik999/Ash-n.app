from collections.abc import Generator
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from config.settings import settings

engine = create_engine(
    settings.sqlalchemy_url,
    pool_pre_ping=True,
    pool_size=10,
    max_overflow=20,
    echo=False,
)

SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
    expire_on_commit=False,
)

def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def init_database() -> None:
    from entities.base import Base
    from entities.chat import Chat
    from entities.message import Message
    from entities.popularity import PopularityAward, TagPairScore, TagScore, TagVisit
    from entities.portfolio import Portfolio, portfolio_posts
    from entities.post import Post
    from entities.post_comment import PostComment
    from entities.post_file import PostFile
    from entities.post_like import PostLike
    from entities.report import Report
    from entities.search_history import SearchHistory
    from entities.seen_post import SeenPost
    from entities.tag import Tag
    from entities.user import User
    from entities.user_affinity import UserAffinity

    Base.metadata.create_all(bind=engine)
