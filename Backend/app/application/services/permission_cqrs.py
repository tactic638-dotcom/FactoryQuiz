from uuid import UUID

from app.application.Cqrs.Permission.Command.CreatePermissionCommand import CreatePermissionCommand
from app.application.Cqrs.Permission.Command.DeletePermissionCommand import DeletePermissionCommand
from app.application.Cqrs.Permission.Command.UpdatePermissionCommand import UpdatePermissionCommand
from app.application.Cqrs.Permission.Query.GetPermission import GetPermission
from app.application.Cqrs.Permission.Query.ListPermissions import ListPermissions
from app.application.services.transactional_cqrs import TransactionalCqrs
from app.domain.entities import Permission


class PermissionCqrsService(TransactionalCqrs):

    def create_permission(self, actor_id: UUID, code: str) -> Permission:
        return self.execute(
            actor_id, "permission.create",
            lambda tx: CreatePermissionCommand(tx).execute_in_transaction(code),
            admin_only=True,
        )

    def list_permissions(self, actor_id: UUID) -> list[Permission]:
        return self.execute(
            actor_id, "permission.read",
            lambda tx: ListPermissions(tx).execute_in_transaction(),
        )

    def get_permission(self, actor_id: UUID, entity_id: UUID) -> Permission:
        return self.execute(
            actor_id, "permission.read",
            lambda tx: GetPermission(tx).execute_in_transaction(entity_id),
        )

    def update_permission(self, actor_id: UUID, entity_id: UUID, code: str) -> Permission:
        return self.execute(
            actor_id, "permission.update",
            lambda tx: UpdatePermissionCommand(tx).execute_in_transaction(entity_id, code),
            admin_only=True,
        )

    def delete_permission(self, actor_id: UUID, entity_id: UUID) -> None:
        return self.execute(
            actor_id, "permission.delete",
            lambda tx: DeletePermissionCommand(tx).execute_in_transaction(entity_id),
            admin_only=True,
        )
