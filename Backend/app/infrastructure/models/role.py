from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .associations import role_permissions
from .base import Base, Identified

if TYPE_CHECKING:
    from .permission import PermissionModel


class RoleModel(Identified, Base):
    __tablename__ = "roles"

    name: Mapped[str] = mapped_column(String(255), unique=True)
    permissions: Mapped[list[PermissionModel]] = relationship(
        secondary=role_permissions, lazy="selectin"
    )
