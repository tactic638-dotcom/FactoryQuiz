from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, JSON, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class DraftPublicationModel(Base):
    __tablename__ = "draft_publications"
    __table_args__ = (
        UniqueConstraint("version_id", "kind", name="uq_published_version_kind"),
        CheckConstraint(
            "(kind = 'quiz' AND quiz_id IS NOT NULL AND poll_id IS NULL) OR "
            "(kind = 'poll' AND poll_id IS NOT NULL AND quiz_id IS NULL)",
            name="ck_draft_publication_target",
        ),
    )

    draft_id: Mapped[UUID] = mapped_column(primary_key=True)
    version_id: Mapped[UUID] = mapped_column()
    kind: Mapped[str] = mapped_column(String(4))
    quiz_id: Mapped[UUID | None] = mapped_column(ForeignKey("quizzes.id", ondelete="CASCADE"), unique=True)
    poll_id: Mapped[UUID | None] = mapped_column(ForeignKey("polls.id", ondelete="CASCADE"), unique=True)
    payload: Mapped[dict] = mapped_column(JSON().with_variant(JSONB, "postgresql"))
