from uuid import UUID

from app.application.Cqrs.User.Command.CreateUserCommand import CreateUserCommand
from app.application.Cqrs.User.Command.DeleteUserCommand import DeleteUserCommand
from app.application.Cqrs.User.Command.UpdateUserCommand import UpdateUserCommand
from app.application.Cqrs.User.Query.GetUser import GetUser
from app.application.Cqrs.User.Query.ListUsers import ListUsers
from app.application.Cqrs.User.Query.GetUserEffectivePermissions import GetUserEffectivePermissions
from app.application.services.transactional_cqrs import TransactionalCqrs
from app.domain.entities import User


class UserCqrsService(TransactionalCqrs):

    def create_user(self, actor_id: UUID, username: str, role_ids: frozenset[UUID], permission_ids: frozenset[UUID]) -> User:
        return self.execute(
            actor_id, "user.create",
            lambda tx: CreateUserCommand(tx).execute_in_transaction(username, role_ids, permission_ids),
            admin_only=True,
        )

    def list_users(self, actor_id: UUID) -> list[User]:
        return self.execute(
            actor_id, "user.read",
            lambda tx: ListUsers(tx).execute_in_transaction(),
        )

    def get_user(self, actor_id: UUID, entity_id: UUID) -> User:
        return self.execute(
            actor_id, "user.read",
            lambda tx: GetUser(tx).execute_in_transaction(entity_id),
        )

    def update_user(self, actor_id: UUID, entity_id: UUID, username: str, role_ids: frozenset[UUID], permission_ids: frozenset[UUID]) -> User:
        return self.execute(
            actor_id, "user.update",
            lambda tx: UpdateUserCommand(tx).execute_in_transaction(entity_id, username, role_ids, permission_ids),
            admin_only=True,
        )

    def delete_user(self, actor_id: UUID, entity_id: UUID) -> None:
        return self.execute(
            actor_id, "user.delete",
            lambda tx: DeleteUserCommand(tx).execute_in_transaction(entity_id),
            admin_only=True,
        )

    def get_user_effective_permissions(self, actor_id: UUID, entity_id: UUID) -> list[UUID]:
        return self.execute(
            actor_id, "user.read",
            lambda tx: sorted(GetUserEffectivePermissions(tx).execute_in_transaction(entity_id)),
        )
