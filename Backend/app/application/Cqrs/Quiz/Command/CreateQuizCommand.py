from dataclasses import dataclass
from uuid import uuid4

from app.application.Cqrs._validation import clean_text
from app.application.ports.unit_of_work import IUnitOfWork
from app.domain.entities import Quiz


@dataclass(slots=True)
class CreateQuizCommand:
    work: IUnitOfWork

    def execute(self, title: str) -> Quiz:
        """Create a quiz in a transaction owned by this command."""
        with self.work.transaction():
            return self.execute_in_transaction(title)

    def execute_in_transaction(self, title: str) -> Quiz:
        """Create a quiz inside a transaction owned by the caller."""
        title = clean_text(title, 255)
        entity = Quiz(id=uuid4(), title=title)
        self.work.quizzes.add(entity)
        return entity
