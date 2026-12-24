from dataclasses import dataclass
from uuid import UUID

from app.application.Cqrs._validation import clean_text, require, validate_ids
from app.application.ports.unit_of_work import IUnitOfWork
from app.domain.entities import User


@dataclass(slots=True)
class UpdateUserCommand:
    work: IUnitOfWork

    def execute(
        self,
        entity_id: UUID,
        username: str,
        role_ids: frozenset[UUID] = frozenset(),
        permission_ids: frozenset[UUID] = frozenset(),
    ) -> User:
        with self.work.transaction():
            return self.execute_in_transaction(entity_id, username, role_ids, permission_ids)

    def execute_in_transaction(
        self,
        entity_id: UUID,
        username: str,
        role_ids: frozenset[UUID] = frozenset(),
        permission_ids: frozenset[UUID] = frozenset(),
    ) -> User:
        require(self.work.users, entity_id)
        username = clean_text(username, 255)
        role_ids = validate_ids(self.work.roles, role_ids)
        permission_ids = validate_ids(self.work.permissions, permission_ids)
        entity = User(id=entity_id, username=username, role_ids=role_ids, permission_ids=permission_ids)
        self.work.users.update(entity)
        return entity
