from dataclasses import dataclass
from uuid import UUID

from .entity import Entity


@dataclass(frozen=True, slots=True)
class Quiz(Entity):
    title: str
