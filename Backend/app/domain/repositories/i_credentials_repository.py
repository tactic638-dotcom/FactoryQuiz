from abc import ABC, abstractmethod
from uuid import UUID


class ICredentialsRepository(ABC):
    @abstractmethod
    def store(self, user_id: UUID, password_hash: str) -> None: ...

    @abstractmethod
    def find(self, username: str) -> tuple[UUID, str] | None: ...

    @abstractmethod
    def exists(self, user_id: UUID) -> bool: ...

    @abstractmethod
    def update_hash(self, user_id: UUID, password_hash: str) -> None: ...

    @abstractmethod
    def delete(self, user_id: UUID) -> bool: ...
