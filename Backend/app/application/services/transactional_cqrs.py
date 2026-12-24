from collections.abc import Callable
from dataclasses import dataclass
from typing import TypeVar
from uuid import UUID

from app.application.ports.unit_of_work import IUnitOfWork
from app.application.services.access import has_admin_role

T = TypeVar("T")


class CqrsActorNotFound(LookupError):
    pass


class CqrsAccessDenied(PermissionError):
    pass


@dataclass(slots=True)
class TransactionalCqrs:
    work: IUnitOfWork

    def execute(
        self,
        actor_id: UUID,
        permission: str,
        operation: Callable[[IUnitOfWork], T],
        *,
        admin_only: bool = False,
    ) -> T:
        with self.work.transaction() as tx:
            actor = tx.users.get(actor_id)
            if actor is None:
                raise CqrsActorNotFound
            roles = tx.roles.get_many(actor.role_ids)
            if not has_admin_role(roles):
                if admin_only:
                    raise CqrsAccessDenied
                required = tx.permissions.get_by_code(permission)
                effective = actor.permission_ids.union(*(role.permission_ids for role in roles))
                if required is None or required.id not in effective:
                    raise CqrsAccessDenied
            return operation(tx)
