from typing import TypeVar
from uuid import UUID

from app.domain.entities import Entity
from app.domain.errors import EntityNotFound, InvalidEntity
from app.domain.repositories import IRepository

T = TypeVar("T", bound=Entity)


def require(repository: IRepository[T], entity_id: UUID) -> T:
    entity = repository.get(entity_id)
    if entity is None:
        raise EntityNotFound(entity_id)
    return entity


def clean_text(value: str, max_length: int | None = None) -> str:
    value = value.strip()
    if not value:
        raise InvalidEntity("Text must not be empty")
    if max_length is not None and len(value) > max_length:
        raise InvalidEntity(f"Text must be at most {max_length} characters")
    return value


def validate_ids(repository: IRepository[T], ids: frozenset[UUID]) -> frozenset[UUID]:
    ids = frozenset(ids)
    missing = ids.difference(entity.id for entity in repository.get_many(ids))
    if missing:
        raise EntityNotFound(min(missing))
    return ids
