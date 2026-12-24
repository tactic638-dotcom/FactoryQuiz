from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base, Identified

if TYPE_CHECKING:
    from .question import QuestionModel


class QuizModel(Identified, Base):
    __tablename__ = "quizzes"

    title: Mapped[str] = mapped_column(String(255))
    questions: Mapped[list["QuestionModel"]] = relationship(
        back_populates="quiz", cascade="all, delete-orphan", passive_deletes=True
    )
