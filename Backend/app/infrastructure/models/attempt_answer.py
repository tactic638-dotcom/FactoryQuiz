from __future__ import annotations

from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, Identified


class AttemptAnswerModel(Identified, Base):
    __tablename__ = "attempt_answers"
    __table_args__ = (
        CheckConstraint("(question_id IS NULL) <> (poll_question_id IS NULL)", name="ck_answer_one_question"),
        UniqueConstraint("attempt_id", "question_id"),
        UniqueConstraint("attempt_id", "poll_question_id"),
    )

    attempt_id: Mapped[UUID] = mapped_column(
        ForeignKey("assessment_attempts.id", ondelete="CASCADE"),
        ForeignKey("answers.attempt_id", name="fk_attempt_answers_answers", ondelete="CASCADE"),
        index=True,
    )
    question_id: Mapped[UUID | None] = mapped_column(ForeignKey("questions.id"), index=True)
    poll_question_id: Mapped[UUID | None] = mapped_column(ForeignKey("poll_questions.id"), index=True)
    value: Mapped[str] = mapped_column(Text)
