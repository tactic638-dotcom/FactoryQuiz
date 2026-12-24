from dataclasses import dataclass
from app.application.ports.unit_of_work import IUnitOfWork
from app.domain.entities import PollQuestion


@dataclass(slots=True)
class ListPollQuestions:
    work: IUnitOfWork

    def execute(self) -> list[PollQuestion]:
        with self.work.transaction():
            return self.execute_in_transaction()

    def execute_in_transaction(self) -> list[PollQuestion]:
        return self.work.poll_questions.list()
