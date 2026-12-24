from dataclasses import dataclass
from uuid import UUID

from .entity import Entity


@dataclass(frozen=True, slots=True)
class User(Entity):
    username: str
    role_ids: frozenset[UUID] = frozenset()
    permission_ids: frozenset[UUID] = frozenset()
