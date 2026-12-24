from dataclasses import dataclass
from uuid import UUID, uuid4

from app.application.Cqrs._validation import clean_text, validate_ids
from app.application.ports.unit_of_work import IUnitOfWork
from app.domain.entities import Role


@dataclass(slots=True)
class CreateRoleCommand:
    work: IUnitOfWork

    def execute(self, name: str, permission_ids: frozenset[UUID] = frozenset()) -> Role:
        with self.work.transaction():
            return self.execute_in_transaction(name, permission_ids)

    def execute_in_transaction(
        self,
        name: str,
        permission_ids: frozenset[UUID] = frozenset(),
    ) -> Role:
        name = clean_text(name, 255)
        permission_ids = validate_ids(self.work.permissions, permission_ids)
        entity = Role(id=uuid4(), name=name, permission_ids=permission_ids)
        self.work.roles.add(entity)
        return entity
