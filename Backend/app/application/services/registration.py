from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import Literal

from app.application.Cqrs.Permission.Command.CreatePermissionCommand import CreatePermissionCommand
from app.application.Cqrs.Role.Command.CreateRoleCommand import CreateRoleCommand
from app.application.Cqrs.User.Command.RegisterUserCommand import RegisterUserCommand
from app.application.ports.unit_of_work import IUnitOfWork
from app.domain.entities import User

RegistrationRole = Literal["user", "admin"]
CATALOG_PERMISSIONS = ("quiz.read", "question.read", "poll.read", "poll_question.read")


@dataclass(slots=True)
class RegistrationService:
    work: IUnitOfWork
    hash_password: Callable[[str], str]

    def register(self, username: str, password: str, role: RegistrationRole = "user") -> User:
        with self.work.transaction() as tx:
            user = RegisterUserCommand(tx, self.hash_password).execute_in_transaction(username, password)
            tx.lock_registration_roles()
            name = "admin" if role == "admin" else "player"
            assigned = tx.roles.get_by_name(name)
            if assigned is None:
                assigned = CreateRoleCommand(tx).execute_in_transaction(name)
            if role == "user":
                permissions = frozenset(
                    (tx.permissions.get_by_code(code) or
                     CreatePermissionCommand(tx).execute_in_transaction(code)).id
                    for code in CATALOG_PERMISSIONS
                )
                if not permissions.issubset(assigned.permission_ids):
                    tx.roles.update(replace(assigned, permission_ids=assigned.permission_ids | permissions))
            user = replace(user, role_ids=frozenset({assigned.id}))
            tx.users.update(user)
            return user
