from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base, Identified

if TYPE_CHECKING:
    from .poll_question import PollQuestionModel


class PollModel(Identified, Base):
    __tablename__ = "polls"

    title: Mapped[str] = mapped_column(String(255))
    questions: Mapped[list["PollQuestionModel"]] = relationship(
        back_populates="poll", cascade="all, delete-orphan", passive_deletes=True
    )
