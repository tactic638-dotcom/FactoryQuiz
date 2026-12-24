from dataclasses import dataclass
from uuid import uuid4

from app.application.Cqrs._validation import clean_text
from app.application.ports.unit_of_work import IUnitOfWork
from app.domain.entities import Permission


@dataclass(slots=True)
class CreatePermissionCommand:
    work: IUnitOfWork

    def execute(self, code: str) -> Permission:
        with self.work.transaction():
            return self.execute_in_transaction(code)

    def execute_in_transaction(self, code: str) -> Permission:
        code = clean_text(code, 255)
        entity = Permission(id=uuid4(), code=code)
        self.work.permissions.add(entity)
        return entity
