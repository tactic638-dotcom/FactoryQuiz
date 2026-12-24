from dataclasses import dataclass
from uuid import UUID

from app.application.Cqrs._validation import clean_text, require
from app.application.ports.unit_of_work import IUnitOfWork
from app.domain.entities import PollQuestion


@dataclass(slots=True)
class UpdatePollQuestionCommand:
    work: IUnitOfWork

    def execute(self, entity_id: UUID, poll_id: UUID, text: str) -> PollQuestion:
        with self.work.transaction():
            return self.execute_in_transaction(entity_id, poll_id, text)

    def execute_in_transaction(self, entity_id: UUID, poll_id: UUID, text: str) -> PollQuestion:
        require(self.work.poll_questions, entity_id)
        require(self.work.polls, poll_id)
        text = clean_text(text)
        entity = PollQuestion(id=entity_id, poll_id=poll_id, text=text)
        self.work.poll_questions.update(entity)
        return entity
