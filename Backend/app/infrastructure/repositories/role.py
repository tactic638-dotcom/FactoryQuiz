from sqlalchemy import select

from app.domain.entities import Role
from app.domain.repositories import IRoleRepository
from app.infrastructure.models import RoleModel, PermissionModel
from app.infrastructure.repositories.base import SqlAlchemyRepository


class RoleRepository(SqlAlchemyRepository[Role, RoleModel], IRoleRepository):
    entity = Role
    model = RoleModel
    links = {"permission_ids": ("permissions", PermissionModel)}

    def get_by_name(self, name: str) -> Role | None:
        row = self.session.scalar(select(RoleModel).where(RoleModel.name == name))
        return self._to_entity(row) if row is not None else None
