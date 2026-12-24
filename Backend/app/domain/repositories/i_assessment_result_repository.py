from abc import ABC, abstractmethod
from uuid import UUID

from app.domain.entities.assessment_result import AssessmentResult


class IAssessmentResultRepository(ABC):
    @abstractmethod
    def add(self, result: AssessmentResult) -> None: ...

    @abstractmethod
    def get(self, attempt_id: UUID) -> AssessmentResult | None: ...
