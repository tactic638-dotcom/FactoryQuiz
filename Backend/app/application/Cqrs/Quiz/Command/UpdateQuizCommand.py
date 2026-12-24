from dataclasses import dataclass
from uuid import UUID

from app.application.Cqrs._validation import clean_text, require
from app.application.ports.unit_of_work import IUnitOfWork
from app.domain.entities import Quiz


@dataclass(slots=True)
class UpdateQuizCommand:
    work: IUnitOfWork

    def execute(self, entity_id: UUID, title: str) -> Quiz:
        with self.work.transaction():
            return self.execute_in_transaction(entity_id, title)

    def execute_in_transaction(self, entity_id: UUID, title: str) -> Quiz:
        require(self.work.quizzes, entity_id)
        title = clean_text(title, 255)
        entity = Quiz(id=entity_id, title=title)
        self.work.quizzes.update(entity)
        return entity
