from sqlalchemy import select

from app.domain.entities import Permission
from app.domain.repositories import IPermissionRepository
from app.infrastructure.models import PermissionModel
from app.infrastructure.repositories.base import SqlAlchemyRepository


class PermissionRepository(SqlAlchemyRepository[Permission, PermissionModel], IPermissionRepository):
    entity = Permission
    model = PermissionModel

    def get_by_code(self, code: str) -> Permission | None:
        row = self.session.scalar(select(PermissionModel).where(PermissionModel.code == code))
        return self._to_entity(row) if row is not None else None
