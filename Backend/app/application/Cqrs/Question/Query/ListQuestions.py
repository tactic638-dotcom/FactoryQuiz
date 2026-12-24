from dataclasses import dataclass
from app.application.ports.unit_of_work import IUnitOfWork
from app.domain.entities import Question


@dataclass(slots=True)
class ListQuestions:
    work: IUnitOfWork

    def execute(self) -> list[Question]:
        with self.work.transaction():
            return self.execute_in_transaction()

    def execute_in_transaction(self) -> list[Question]:
        return self.work.questions.list()
