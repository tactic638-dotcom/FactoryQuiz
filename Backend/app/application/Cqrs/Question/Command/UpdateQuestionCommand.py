from dataclasses import dataclass
from uuid import UUID

from app.application.Cqrs._validation import clean_text, require
from app.application.ports.unit_of_work import IUnitOfWork
from app.domain.entities import Question


@dataclass(slots=True)
class UpdateQuestionCommand:
    work: IUnitOfWork

    def execute(self, entity_id: UUID, quiz_id: UUID, text: str) -> Question:
        with self.work.transaction():
            return self.execute_in_transaction(entity_id, quiz_id, text)

    def execute_in_transaction(self, entity_id: UUID, quiz_id: UUID, text: str) -> Question:
        require(self.work.questions, entity_id)
        require(self.work.quizzes, quiz_id)
        text = clean_text(text)
        entity = Question(id=entity_id, quiz_id=quiz_id, text=text)
        self.work.questions.update(entity)
        return entity
