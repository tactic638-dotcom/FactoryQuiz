from dataclasses import dataclass
from uuid import UUID

from app.application.Cqrs._validation import require
from app.application.ports.unit_of_work import IUnitOfWork
from app.domain.entities import PollQuestion


@dataclass(slots=True)
class ListPollQuestionsForPoll:
    work: IUnitOfWork

    def execute(self, parent_id: UUID) -> list[PollQuestion]:
        with self.work.transaction():
            return self.execute_in_transaction(parent_id)

    def execute_in_transaction(self, parent_id: UUID) -> list[PollQuestion]:
        require(self.work.polls, parent_id)
        return self.work.poll_questions.list_for_poll(parent_id)
