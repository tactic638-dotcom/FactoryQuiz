from getpass import getpass

from app.application.Cqrs.Role.Command.CreateRoleCommand import CreateRoleCommand
from app.application.Cqrs.User.Command.RegisterUserCommand import RegisterUserCommand
from app.domain.entities import User
from app.infrastructure.db_context import DbContext
from app.infrastructure.security import passwords


def main() -> None:
    username = input("Admin username: ")
    password = getpass("Admin password: ")
    db = DbContext.from_env()
    try:
        with db.unit_of_work().transaction() as work:
            users = work.users
            roles = work.roles
            role = roles.get_by_name("admin")
            if role is None:
                role = CreateRoleCommand(work).execute_in_transaction("admin")
            user = RegisterUserCommand(work, passwords.hash).execute_in_transaction(username, password)
            users.update(User(user.id, user.username, frozenset({role.id})))
    finally:
        db.close()


if __name__ == "__main__":
    main()
