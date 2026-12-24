from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from .answers import Answers, AttemptAnswer
from .entity import Entity


@dataclass(frozen=True, slots=True)
class AssessmentAttempt(Entity):
    user_id: UUID
    quiz_id: UUID | None = None
    poll_id: UUID | None = None
    answer_set: Answers | None = None
    submitted_at: datetime | None = None
    assessment_snapshot: dict | None = None

    @property
    def answers(self) -> tuple[AttemptAnswer, ...]:
        return self.answer_set.entries if self.answer_set is not None else ()
