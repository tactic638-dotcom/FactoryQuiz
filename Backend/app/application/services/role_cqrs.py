from uuid import UUID

from app.application.Cqrs.Role.Command.CreateRoleCommand import CreateRoleCommand
from app.application.Cqrs.Role.Command.DeleteRoleCommand import DeleteRoleCommand
from app.application.Cqrs.Role.Command.UpdateRoleCommand import UpdateRoleCommand
from app.application.Cqrs.Role.Query.GetRole import GetRole
from app.application.Cqrs.Role.Query.ListRoles import ListRoles
from app.application.services.transactional_cqrs import TransactionalCqrs
from app.domain.entities import Role


class RoleCqrsService(TransactionalCqrs):

    def create_role(self, actor_id: UUID, name: str, permission_ids: frozenset[UUID]) -> Role:
        return self.execute(
            actor_id, "role.create",
            lambda tx: CreateRoleCommand(tx).execute_in_transaction(name, permission_ids),
            admin_only=True,
        )

    def list_roles(self, actor_id: UUID) -> list[Role]:
        return self.execute(
            actor_id, "role.read",
            lambda tx: ListRoles(tx).execute_in_transaction(),
        )

    def get_role(self, actor_id: UUID, entity_id: UUID) -> Role:
        return self.execute(
            actor_id, "role.read",
            lambda tx: GetRole(tx).execute_in_transaction(entity_id),
        )

    def update_role(self, actor_id: UUID, entity_id: UUID, name: str, permission_ids: frozenset[UUID]) -> Role:
        return self.execute(
            actor_id, "role.update",
            lambda tx: UpdateRoleCommand(tx).execute_in_transaction(entity_id, name, permission_ids),
            admin_only=True,
        )

    def delete_role(self, actor_id: UUID, entity_id: UUID) -> None:
        return self.execute(
            actor_id, "role.delete",
            lambda tx: DeleteRoleCommand(tx).execute_in_transaction(entity_id),
            admin_only=True,
        )
