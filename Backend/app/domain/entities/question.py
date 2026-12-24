from dataclasses import dataclass
from uuid import UUID

from .entity import Entity


@dataclass(frozen=True, slots=True)
class Question(Entity):
    quiz_id: UUID
    text: str
