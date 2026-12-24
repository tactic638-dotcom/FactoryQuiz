from datetime import datetime
from uuid import UUID

from sqlalchemy import BigInteger, DateTime, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class ArticleIndex(Base):
    __tablename__ = "article_index"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)
    object_key: Mapped[str] = mapped_column(String(512), unique=True)

    views: Mapped[int | None] = mapped_column(BigInteger)
    positive_votes: Mapped[int | None] = mapped_column(BigInteger)
    popularity_measured_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class CommonsImage(Base):
    __tablename__ = "commons_images"

    id: Mapped[UUID] = mapped_column(primary_key=True)
    object_key: Mapped[str] = mapped_column(String(512), unique=True)
