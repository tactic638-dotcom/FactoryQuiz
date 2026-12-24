from dataclasses import dataclass
from app.application.ports.unit_of_work import IUnitOfWork
from app.domain.entities import Role


@dataclass(slots=True)
class ListRoles:
    work: IUnitOfWork

    def execute(self) -> list[Role]:
        with self.work.transaction():
            return self.execute_in_transaction()

    def execute_in_transaction(self) -> list[Role]:
        return self.work.roles.list()
