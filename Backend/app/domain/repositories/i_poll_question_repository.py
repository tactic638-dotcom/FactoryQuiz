from abc import abstractmethod
from uuid import UUID

from app.domain.entities import PollQuestion
from .base import IRepository


class IPollQuestionRepository(IRepository[PollQuestion]):
    @abstractmethod
    def list_for_poll(
        self, poll_id: UUID, *, offset: int = 0, limit: int | None = None
    ) -> list[PollQuestion]: ...

    @abstractmethod
    def count_for_poll(self, poll_id: UUID) -> int: ...

    @abstractmethod
    def set_archived(self, entity_id: UUID, archived: bool) -> None: ...
