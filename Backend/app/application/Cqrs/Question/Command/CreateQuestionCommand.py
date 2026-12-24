from dataclasses import dataclass
from uuid import UUID, uuid4

from app.application.Cqrs._validation import clean_text, require
from app.application.ports.unit_of_work import IUnitOfWork
from app.domain.entities import Question


@dataclass(slots=True)
class CreateQuestionCommand:
    work: IUnitOfWork

    def execute(self, quiz_id: UUID, text: str) -> Question:
        with self.work.transaction():
            return self.execute_in_transaction(quiz_id, text)

    def execute_in_transaction(self, quiz_id: UUID, text: str) -> Question:
        require(self.work.quizzes, quiz_id)
        text = clean_text(text)
        entity = Question(id=uuid4(), quiz_id=quiz_id, text=text)
        self.work.questions.add(entity)
        return entity
