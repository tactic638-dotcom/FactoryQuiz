from abc import ABC, abstractmethod
from uuid import UUID

from app.domain.entities.published_draft import Kind


class IAssessmentVersionRepository(ABC):
    @abstractmethod
    def record(
        self, kind: Kind, assessment_id: UUID, snapshot: dict, *,
        event_type: str = "assessment_initialized", actor_id: UUID | None = None,
        restored_from: int | None = None,
    ) -> int: ...

    @abstractmethod
    def get(self, kind: Kind, assessment_id: UUID, number: int | None = None) -> dict | None: ...

    @abstractmethod
    def list(self, kind: Kind, assessment_id: UUID) -> list[dict]: ...
