from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import ForeignKey, Text, false
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base, Identified

if TYPE_CHECKING:
    from .quiz import QuizModel


class QuestionModel(Identified, Base):
    __tablename__ = "questions"

    quiz_id: Mapped[UUID] = mapped_column(ForeignKey("quizzes.id", ondelete="CASCADE"), index=True)
    archived: Mapped[bool] = mapped_column(server_default=false())
    text: Mapped[str] = mapped_column(Text)
    quiz: Mapped[QuizModel] = relationship(back_populates="questions")
