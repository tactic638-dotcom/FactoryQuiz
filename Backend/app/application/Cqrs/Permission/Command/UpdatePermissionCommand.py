from dataclasses import dataclass
from uuid import UUID

from app.application.Cqrs._validation import clean_text, require
from app.application.ports.unit_of_work import IUnitOfWork
from app.domain.entities import Permission


@dataclass(slots=True)
class UpdatePermissionCommand:
    work: IUnitOfWork

    def execute(self, entity_id: UUID, code: str) -> Permission:
        with self.work.transaction():
            return self.execute_in_transaction(entity_id, code)

    def execute_in_transaction(self, entity_id: UUID, code: str) -> Permission:
        require(self.work.permissions, entity_id)
        code = clean_text(code, 255)
        entity = Permission(id=entity_id, code=code)
        self.work.permissions.update(entity)
        return entity
