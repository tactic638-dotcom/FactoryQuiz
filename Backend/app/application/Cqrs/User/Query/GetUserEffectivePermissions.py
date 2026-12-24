from dataclasses import dataclass
from uuid import UUID

from app.application.Cqrs._validation import require
from app.application.ports.unit_of_work import IUnitOfWork


@dataclass(slots=True)
class GetUserEffectivePermissions:
    work: IUnitOfWork

    def execute(self, user_id: UUID) -> frozenset[UUID]:
        with self.work.transaction():
            return self.execute_in_transaction(user_id)

    def execute_in_transaction(self, user_id: UUID) -> frozenset[UUID]:
        user = require(self.work.users, user_id)
        permission_ids = set(user.permission_ids)
        for role_id in user.role_ids:
            permission_ids.update(require(self.work.roles, role_id).permission_ids)
        return frozenset(permission_ids)
