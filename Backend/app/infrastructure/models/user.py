from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .associations import user_permissions, user_roles
from .base import Base, Identified

if TYPE_CHECKING:
    from .permission import PermissionModel
    from .role import RoleModel


class UserModel(Identified, Base):
    __tablename__ = "users"

    username: Mapped[str] = mapped_column(String(255), unique=True)
    roles: Mapped[list[RoleModel]] = relationship(secondary=user_roles, lazy="selectin")
    permissions: Mapped[list[PermissionModel]] = relationship(
        secondary=user_permissions, lazy="selectin"
    )
