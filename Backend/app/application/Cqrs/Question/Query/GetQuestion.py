from dataclasses import dataclass
from uuid import UUID
from app.application.Cqrs._validation import require
from app.application.ports.unit_of_work import IUnitOfWork
from app.domain.entities import Question


@dataclass(slots=True)
class GetQuestion:
    work: IUnitOfWork

    def execute(self, entity_id: UUID) -> Question:
        with self.work.transaction():
            return self.execute_in_transaction(entity_id)

    def execute_in_transaction(self, entity_id: UUID) -> Question:
        return require(self.work.questions, entity_id)
