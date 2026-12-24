from dataclasses import dataclass
from uuid import UUID
from app.application.Cqrs._validation import require
from app.application.ports.unit_of_work import IUnitOfWork
from app.domain.entities import Poll


@dataclass(slots=True)
class GetPoll:
    work: IUnitOfWork

    def execute(self, entity_id: UUID) -> Poll:
        with self.work.transaction():
            return self.execute_in_transaction(entity_id)

    def execute_in_transaction(self, entity_id: UUID) -> Poll:
        return require(self.work.polls, entity_id)
