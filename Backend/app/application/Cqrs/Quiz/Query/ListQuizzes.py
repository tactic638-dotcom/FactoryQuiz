from dataclasses import dataclass
from app.application.ports.unit_of_work import IUnitOfWork
from app.domain.entities import Quiz


@dataclass(slots=True)
class ListQuizzes:
    work: IUnitOfWork

    def execute(self) -> list[Quiz]:
        with self.work.transaction():
            return self.execute_in_transaction()

    def execute_in_transaction(self) -> list[Quiz]:
        return self.work.quizzes.list()
