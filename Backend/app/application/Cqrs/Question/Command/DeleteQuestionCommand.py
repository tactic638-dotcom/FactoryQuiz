from dataclasses import dataclass
from uuid import UUID
from app.application.ports.unit_of_work import IUnitOfWork


@dataclass(slots=True)
class DeleteQuestionCommand:
    work: IUnitOfWork

    def execute(self, entity_id: UUID) -> None:
        with self.work.transaction():
            return self.execute_in_transaction(entity_id)

    def execute_in_transaction(self, entity_id: UUID) -> None:
        self.work.questions.delete(entity_id)
