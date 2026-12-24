from dataclasses import dataclass
from uuid import UUID

from .entity import Entity


@dataclass(frozen=True, slots=True)
class Role(Entity):
    name: str
    permission_ids: frozenset[UUID] = frozenset()
