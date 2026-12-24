from abc import ABC, abstractmethod
from uuid import UUID

from app.domain.entities.adaptation import AdaptationProfile


class IAdaptationRepository(ABC):
    @abstractmethod
    def get_for_update(self, user_id: UUID, topic: str) -> AdaptationProfile: ...

    @abstractmethod
    def save(self, user_id: UUID, topic: str, profile: AdaptationProfile) -> None: ...

    @abstractmethod
    def list(self, user_id: UUID) -> dict[str, AdaptationProfile]: ...
