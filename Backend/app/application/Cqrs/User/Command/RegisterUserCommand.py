from collections.abc import Callable
from dataclasses import dataclass

from app.application.Cqrs.User.Command.CreateUserCommand import CreateUserCommand
from app.application.ports.unit_of_work import IUnitOfWork
from app.domain.entities import User
from app.domain.errors import InvalidEntity


@dataclass(slots=True)
class RegisterUserCommand:
    work: IUnitOfWork
    hash_password: Callable[[str], str]

    def execute(self, username: str, password: str) -> User:
        with self.work.transaction():
            return self.execute_in_transaction(username, password)

    def execute_in_transaction(self, username: str, password: str) -> User:
        if not 12 <= len(password) <= 128:
            raise InvalidEntity("Password must contain 12 to 128 characters")
        password_hash = self.hash_password(password)
        user = CreateUserCommand(self.work).execute_in_transaction(username)
        self.work.credentials.store(user.id, password_hash)
        return user
