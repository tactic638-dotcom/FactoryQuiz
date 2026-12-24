from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base

if TYPE_CHECKING:
    from .assessment_attempt import AssessmentAttemptModel
    from .attempt_answer import AttemptAnswerModel


class AnswersModel(Base):
    __tablename__ = "answers"

    attempt_id: Mapped[UUID] = mapped_column(
        ForeignKey("assessment_attempts.id", ondelete="CASCADE"), primary_key=True
    )
    attempt: Mapped[AssessmentAttemptModel] = relationship(back_populates="answer_set")
    entries: Mapped[list[AttemptAnswerModel]] = relationship(
        cascade="all, delete-orphan", passive_deletes=True, lazy="selectin"
    )
