from datetime import datetime
from uuid import UUID, uuid4

from pgvector.sqlalchemy import VECTOR
from sqlalchemy import BigInteger, Boolean, CheckConstraint, DateTime, ForeignKey, String, Text, UniqueConstraint, false, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

EMBEDDING_DIMENSIONS = 1536


class Base(DeclarativeBase):
    pass


class SourceVersion(Base):
    __tablename__ = "source_versions"
    __table_args__ = (UniqueConstraint("source_id", "version"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    source_id: Mapped[str] = mapped_column(String(255))
    version: Mapped[str] = mapped_column(String(128))
    url: Mapped[str] = mapped_column(Text)
    title: Mapped[str] = mapped_column(Text)
    published_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class ArticleChunk(Base):
    __tablename__ = "article_chunks"
    __table_args__ = (
        UniqueConstraint("source_version_id", "position"),
        CheckConstraint("position >= 0", name="ck_article_chunks_position"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    source_version_id: Mapped[UUID] = mapped_column(
        ForeignKey("source_versions.id", ondelete="CASCADE")
    )
    position: Mapped[int]
    section_index: Mapped[int | None]
    section_heading: Mapped[str | None] = mapped_column(Text)
    text: Mapped[str] = mapped_column(Text)
    embedding_model: Mapped[str] = mapped_column(String(128), index=True)
    embedding: Mapped[list[float]] = mapped_column(VECTOR())


class Draft(Base):
    __tablename__ = "drafts"
    __table_args__ = (
        CheckConstraint("kind IN ('quiz', 'poll')", name="ck_drafts_kind"),
        CheckConstraint(
            "status IN ('draft', 'approved', 'rejected')", name="ck_drafts_status"
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    source_version_id: Mapped[UUID] = mapped_column(ForeignKey("source_versions.id"), index=True)
    kind: Mapped[str] = mapped_column(String(16))
    status: Mapped[str] = mapped_column(String(16), default="draft", index=True)
    payload: Mapped[dict] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

class RawSnapshot(Base):
    __tablename__ = "raw_snapshots"
    __table_args__ = (UniqueConstraint("bucket", "object_key"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    article_id: Mapped[int] = mapped_column(BigInteger, index=True)
    bucket: Mapped[str] = mapped_column(String(63))
    object_key: Mapped[str] = mapped_column(String(512))
    payload: Mapped[dict] = mapped_column(JSONB)
    imported_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

class SnapshotProcessing(Base):
    __tablename__ = "snapshot_processing"

    snapshot_id: Mapped[UUID] = mapped_column(
        ForeignKey("raw_snapshots.id", ondelete="CASCADE"), primary_key=True
    )
    requested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    prepared_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    source_version: Mapped[str | None] = mapped_column(String(64))
    source_version_id: Mapped[UUID | None] = mapped_column(ForeignKey("source_versions.id"))
    normalized_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    next_dispatch_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    drafts_requested: Mapped[bool] = mapped_column(Boolean, server_default=false())
    drafts_finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    quiz_generation_error: Mapped[str | None] = mapped_column(Text)
