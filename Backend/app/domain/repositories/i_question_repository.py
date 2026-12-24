from abc import abstractmethod
from uuid import UUID

from app.domain.entities import Question
from .base import IRepository


class IQuestionRepository(IRepository[Question]):
    @abstractmethod
    def list_for_quiz(
        self, quiz_id: UUID, *, offset: int = 0, limit: int | None = None
    ) -> list[Question]: ...

    @abstractmethod
    def count_for_quiz(self, quiz_id: UUID) -> int: ...

    @abstractmethod
    def set_archived(self, entity_id: UUID, archived: bool) -> None: ...
