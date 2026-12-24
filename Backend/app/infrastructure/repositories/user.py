from sqlalchemy import select

from app.domain.entities import User
from app.domain.repositories import IUserRepository
from app.infrastructure.models import UserModel, PermissionModel, RoleModel
from app.infrastructure.repositories.base import SqlAlchemyRepository


class UserRepository(SqlAlchemyRepository[User, UserModel], IUserRepository):
    entity = User
    model = UserModel
    links = {
        "role_ids": ("roles", RoleModel),
        "permission_ids": ("permissions", PermissionModel),
    }

    def get_by_username(self, username: str) -> User | None:
        row = self.session.scalar(select(UserModel).where(UserModel.username == username))
        return self._to_entity(row) if row is not None else None
