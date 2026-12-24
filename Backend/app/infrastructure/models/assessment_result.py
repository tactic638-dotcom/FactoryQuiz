from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class AssessmentResultModel(Base):
    __tablename__ = "assessment_results"

    attempt_id: Mapped[UUID] = mapped_column(ForeignKey("assessment_attempts.id", ondelete="CASCADE"), primary_key=True)
    title: Mapped[str] = mapped_column(String(255))
    kind: Mapped[str] = mapped_column(String(4))
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    answers: Mapped[list[dict]] = mapped_column(JSONB)
    version_number: Mapped[int | None]
