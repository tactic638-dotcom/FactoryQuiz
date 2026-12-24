from dataclasses import dataclass
from app.application.ports.unit_of_work import IUnitOfWork
from app.domain.entities import Poll


@dataclass(slots=True)
class ListPolls:
    work: IUnitOfWork

    def execute(self) -> list[Poll]:
        with self.work.transaction():
            return self.execute_in_transaction()

    def execute_in_transaction(self) -> list[Poll]:
        return self.work.polls.list()
