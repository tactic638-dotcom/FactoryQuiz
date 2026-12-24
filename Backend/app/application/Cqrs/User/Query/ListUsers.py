from dataclasses import dataclass
from app.application.ports.unit_of_work import IUnitOfWork
from app.domain.entities import User


@dataclass(slots=True)
class ListUsers:
    work: IUnitOfWork

    def execute(self) -> list[User]:
        with self.work.transaction():
            return self.execute_in_transaction()

    def execute_in_transaction(self) -> list[User]:
        return self.work.users.list()
