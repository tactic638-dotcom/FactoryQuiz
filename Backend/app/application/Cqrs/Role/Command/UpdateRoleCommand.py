from dataclasses import dataclass
from uuid import UUID

from app.application.Cqrs._validation import clean_text, require, validate_ids
from app.application.ports.unit_of_work import IUnitOfWork
from app.domain.entities import Role


@dataclass(slots=True)
class UpdateRoleCommand:
    work: IUnitOfWork

    def execute(
        self,
        entity_id: UUID,
        name: str,
        permission_ids: frozenset[UUID] = frozenset(),
    ) -> Role:
        with self.work.transaction():
            return self.execute_in_transaction(entity_id, name, permission_ids)

    def execute_in_transaction(
        self,
        entity_id: UUID,
        name: str,
        permission_ids: frozenset[UUID] = frozenset(),
    ) -> Role:
        require(self.work.roles, entity_id)
        name = clean_text(name, 255)
        permission_ids = validate_ids(self.work.permissions, permission_ids)
        entity = Role(id=entity_id, name=name, permission_ids=permission_ids)
        self.work.roles.update(entity)
        return entity
