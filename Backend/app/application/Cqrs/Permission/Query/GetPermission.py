from dataclasses import dataclass
from uuid import UUID
from app.application.Cqrs._validation import require
from app.application.ports.unit_of_work import IUnitOfWork
from app.domain.entities import Permission


@dataclass(slots=True)
class GetPermission:
    work: IUnitOfWork

    def execute(self, entity_id: UUID) -> Permission:
        with self.work.transaction():
            return self.execute_in_transaction(entity_id)

    def execute_in_transaction(self, entity_id: UUID) -> Permission:
        return require(self.work.permissions, entity_id)
