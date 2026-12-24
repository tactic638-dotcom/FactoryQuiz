from abc import ABC, abstractmethod
from uuid import UUID

from app.domain.entities.assessment_attempt import AssessmentAttempt


class IAssessmentAttemptRepository(ABC):
    @abstractmethod
    def add(self, attempt: AssessmentAttempt) -> None: ...

    @abstractmethod
    def pin_open(self, quiz_id: UUID | None, poll_id: UUID | None, snapshot: dict) -> None: ...

    @abstractmethod
    def get(self, attempt_id: UUID, user_id: UUID, *, lock: bool = False) -> AssessmentAttempt | None: ...

    @abstractmethod
    def list_for_user(
        self, user_id: UUID, *, offset: int = 0, limit: int | None = None
    ) -> list[AssessmentAttempt]: ...

    @abstractmethod
    def count_for_user(self, user_id: UUID) -> int: ...

    @abstractmethod
    def delete_draft(self, attempt_id: UUID, user_id: UUID) -> bool: ...

    @abstractmethod
    def submit(self, attempt: AssessmentAttempt) -> None: ...
