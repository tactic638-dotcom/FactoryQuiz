from dataclasses import dataclass
from app.application.ports.unit_of_work import IUnitOfWork
from app.domain.entities import Permission


@dataclass(slots=True)
class ListPermissions:
    work: IUnitOfWork

    def execute(self) -> list[Permission]:
        with self.work.transaction():
            return self.execute_in_transaction()

    def execute_in_transaction(self) -> list[Permission]:
        return self.work.permissions.list()
