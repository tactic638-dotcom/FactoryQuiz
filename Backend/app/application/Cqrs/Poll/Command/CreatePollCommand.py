from dataclasses import dataclass
from uuid import uuid4

from app.application.Cqrs._validation import clean_text
from app.application.ports.unit_of_work import IUnitOfWork
from app.domain.entities import Poll


@dataclass(slots=True)
class CreatePollCommand:
    work: IUnitOfWork

    def execute(self, title: str) -> Poll:
        with self.work.transaction():
            return self.execute_in_transaction(title)

    def execute_in_transaction(self, title: str) -> Poll:
        title = clean_text(title, 255)
        entity = Poll(id=uuid4(), title=title)
        self.work.polls.add(entity)
        return entity
