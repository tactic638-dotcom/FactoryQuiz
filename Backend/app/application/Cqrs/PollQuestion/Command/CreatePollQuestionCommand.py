from dataclasses import dataclass
from uuid import UUID, uuid4

from app.application.Cqrs._validation import clean_text, require
from app.application.ports.unit_of_work import IUnitOfWork
from app.domain.entities import PollQuestion


@dataclass(slots=True)
class CreatePollQuestionCommand:
    work: IUnitOfWork

    def execute(self, poll_id: UUID, text: str) -> PollQuestion:
        with self.work.transaction():
            return self.execute_in_transaction(poll_id, text)

    def execute_in_transaction(self, poll_id: UUID, text: str) -> PollQuestion:
        require(self.work.polls, poll_id)
        text = clean_text(text)
        entity = PollQuestion(id=uuid4(), poll_id=poll_id, text=text)
        self.work.poll_questions.add(entity)
        return entity
