from dataclasses import dataclass
from uuid import UUID

from .entity import Entity


@dataclass(frozen=True, slots=True)
class Permission(Entity):
    code: str
