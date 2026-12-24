from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, String, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class AssessmentVersionModel(Base):
    __tablename__ = "assessment_versions"

    assessment_id: Mapped[UUID] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(4), primary_key=True)
    number: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    snapshot: Mapped[dict] = mapped_column(JSONB)
    event_type: Mapped[str] = mapped_column(String(32), server_default=text("'legacy_snapshot'"))
    actor_id: Mapped[UUID | None]
    restored_from: Mapped[int | None]
