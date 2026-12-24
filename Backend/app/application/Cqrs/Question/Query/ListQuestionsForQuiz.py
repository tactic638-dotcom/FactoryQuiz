from dataclasses import dataclass
from uuid import UUID

from app.application.Cqrs._validation import require
from app.application.ports.unit_of_work import IUnitOfWork
from app.domain.entities import Question


@dataclass(slots=True)
class ListQuestionsForQuiz:
    work: IUnitOfWork

    def execute(self, parent_id: UUID) -> list[Question]:
        with self.work.transaction():
            return self.execute_in_transaction(parent_id)

    def execute_in_transaction(self, parent_id: UUID) -> list[Question]:
        require(self.work.quizzes, parent_id)
        return self.work.questions.list_for_quiz(parent_id)
