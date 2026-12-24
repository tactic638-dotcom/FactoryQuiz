from dataclasses import dataclass
from uuid import UUID

from .entity import Entity


@dataclass(frozen=True, slots=True)
class AttemptAnswer:
    question_id: UUID
    value: str


@dataclass(frozen=True, slots=True)
class Answers(Entity):
    entries: tuple[AttemptAnswer, ...]

    @property
    def assessment_attempt_id(self) -> UUID:
        return self.id

    @property
    def question_ids(self) -> tuple[UUID, ...]:
        return tuple(entry.question_id for entry in self.entries)
