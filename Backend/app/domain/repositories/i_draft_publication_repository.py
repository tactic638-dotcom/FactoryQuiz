from abc import ABC, abstractmethod
from uuid import UUID

from app.domain.entities.published_draft import Kind, PublishedDraft


class IDraftPublicationRepository(ABC):
    @abstractmethod
    def lock(self, version_id: UUID, kind: Kind) -> None: ...

    @abstractmethod
    def find(self, version_id: UUID, kind: Kind) -> PublishedDraft | None: ...

    @abstractmethod
    def add(self, publication: PublishedDraft) -> None: ...

    @abstractmethod
    def find_target(self, kind: Kind, assessment_id: UUID) -> PublishedDraft | None: ...

    @abstractmethod
    def update(self, publication: PublishedDraft) -> None: ...

    @abstractmethod
    def options(self, quiz_id: UUID | None, poll_id: UUID | None) -> dict[UUID, list[dict]]: ...

    @abstractmethod
    def questions(self, quiz_id: UUID | None, poll_id: UUID | None) -> dict[UUID, dict]: ...

    @abstractmethod
    def source_url(self, quiz_id: UUID | None, poll_id: UUID | None) -> str | None: ...
