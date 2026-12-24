from dataclasses import dataclass
from uuid import UUID

from app.application.Cqrs._validation import clean_text, require
from app.application.ports.unit_of_work import IUnitOfWork
from app.domain.entities import Poll


@dataclass(slots=True)
class UpdatePollCommand:
    work: IUnitOfWork

    def execute(self, entity_id: UUID, title: str) -> Poll:
        with self.work.transaction():
            return self.execute_in_transaction(entity_id, title)

    def execute_in_transaction(self, entity_id: UUID, title: str) -> Poll:
        require(self.work.polls, entity_id)
        title = clean_text(title, 255)
        entity = Poll(id=entity_id, title=title)
        self.work.polls.update(entity)
        return entity
