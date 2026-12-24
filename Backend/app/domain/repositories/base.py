from collections.abc import Iterable
from abc import ABC, abstractmethod
from typing import Generic, TypeVar
from uuid import UUID

from app.domain.entities import Entity

T = TypeVar("T", bound=Entity)


class IRepository(ABC, Generic[T]):
    @abstractmethod
    def add(self, entity: T) -> None: ...

    @abstractmethod
    def get(self, entity_id: UUID) -> T | None: ...

    @abstractmethod
    def list(self, *, offset: int = 0, limit: int | None = None) -> list[T]: ...

    @abstractmethod
    def get_many(self, entity_ids: Iterable[UUID]) -> list[T]: ...

    @abstractmethod
    def exists(self, entity_id: UUID) -> bool: ...

    @abstractmethod
    def count(self) -> int: ...

    @abstractmethod
    def update(self, entity: T) -> None: ...

    @abstractmethod
    def delete(self, entity_id: UUID) -> None: ...
