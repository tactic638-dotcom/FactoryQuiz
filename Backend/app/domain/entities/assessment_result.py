from dataclasses import dataclass
from datetime import datetime
from typing import Literal
from uuid import UUID


@dataclass(frozen=True, slots=True)
class ResultAnswer:
    question: str
    answer: str
    correct: bool | None
    image: dict | None = None
    correct_answer: str | None = None
    explanation: str | None = None
    sources: tuple[dict, ...] = ()


@dataclass(frozen=True, slots=True)
class AssessmentResult:
    attempt_id: UUID
    title: str
    kind: Literal["quiz", "poll"]
    submitted_at: datetime
    answers: tuple[ResultAnswer, ...]
    version_number: int | None = None

    @property
    def graded_count(self) -> int:
        return sum(answer.correct is not None for answer in self.answers)

    @property
    def correct_count(self) -> int:
        return sum(answer.correct is True for answer in self.answers)
