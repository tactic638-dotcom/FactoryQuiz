from dataclasses import dataclass
from uuid import UUID, uuid4

from app.application.Cqrs._validation import clean_text, validate_ids
from app.application.ports.unit_of_work import IUnitOfWork
from app.domain.entities import User


@dataclass(slots=True)
class CreateUserCommand:
    work: IUnitOfWork

    def execute(
        self,
        username: str,
        role_ids: frozenset[UUID] = frozenset(),
        permission_ids: frozenset[UUID] = frozenset(),
    ) -> User:
        with self.work.transaction():
            return self.execute_in_transaction(username, role_ids, permission_ids)

    def execute_in_transaction(
        self,
        username: str,
        role_ids: frozenset[UUID] = frozenset(),
        permission_ids: frozenset[UUID] = frozenset(),
    ) -> User:
        username = clean_text(username, 255)
        role_ids = validate_ids(self.work.roles, role_ids)
        permission_ids = validate_ids(self.work.permissions, permission_ids)
        entity = User(id=uuid4(), username=username, role_ids=role_ids, permission_ids=permission_ids)
        self.work.users.add(entity)
        return entity
