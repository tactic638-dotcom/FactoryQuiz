from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, ForeignKey
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base, Identified

if TYPE_CHECKING:
    from .answers import AnswersModel


class AssessmentAttemptModel(Identified, Base):
    __tablename__ = "assessment_attempts"
    __table_args__ = (
        CheckConstraint("(quiz_id IS NULL) <> (poll_id IS NULL)", name="ck_attempt_one_target"),
    )

    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    quiz_id: Mapped[UUID | None] = mapped_column(ForeignKey("quizzes.id"), index=True, default=None)
    poll_id: Mapped[UUID | None] = mapped_column(ForeignKey("polls.id"), index=True, default=None)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    assessment_snapshot: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True))
    answer_set: Mapped[AnswersModel | None] = relationship(
        back_populates="attempt", cascade="all, delete-orphan", passive_deletes=True, lazy="selectin"
    )
