from uuid import UUID

from sqlalchemy import ForeignKey, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class AdaptationProfileModel(Base):
    __tablename__ = "adaptation_profiles"

    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    topic: Mapped[str] = mapped_column(String(160), primary_key=True)
    level: Mapped[int]
    generation: Mapped[int]
    answers: Mapped[list[bool]] = mapped_column(JSONB)
