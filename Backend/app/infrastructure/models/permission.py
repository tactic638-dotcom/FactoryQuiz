from __future__ import annotations


from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, Identified


class PermissionModel(Identified, Base):
    __tablename__ = "permissions"

    code: Mapped[str] = mapped_column(String(255), unique=True)
