from collections.abc import Iterable
from dataclasses import fields
from typing import ClassVar, Generic, TypeVar
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.domain.entities import Entity
from app.domain.errors import EntityNotFound
from app.infrastructure.models import Identified

EntityT = TypeVar("EntityT", bound=Entity)
ModelT = TypeVar("ModelT", bound=Identified)


class SqlAlchemyRepository(Generic[EntityT, ModelT]):
    model: type[ModelT]
    entity: type[EntityT]
    links: ClassVar[dict[str, tuple[str, type[Identified]]]] = {}

    def __init__(self, session: Session):
        self.session = session

    def _to_entity(self, model: ModelT) -> EntityT:
        values = {}
        for field in fields(self.entity):
            if field.name in self.links:
                attribute, _ = self.links[field.name]
                values[field.name] = frozenset(row.id for row in getattr(model, attribute))
            else:
                values[field.name] = getattr(model, field.name)
        return self.entity(**values)

    def _apply(self, model: ModelT, entity: EntityT) -> None:
        for field in fields(entity):
            value = getattr(entity, field.name)
            if field.name in self.links:
                attribute, target = self.links[field.name]
                # Resolve associations in one query per relationship.
                statement = select(target).where(target.id.in_(value))
                rows = list(self.session.scalars(statement)) if value else []
                missing = value.difference(row.id for row in rows)
                if missing:
                    raise EntityNotFound(min(missing))
                setattr(model, attribute, rows)
            else:
                setattr(model, field.name, value)

    def add(self, entity: EntityT) -> None:
        row = self.model()
        self._apply(row, entity)
        self.session.add(row)
        self.session.flush()

    def get(self, entity_id: UUID) -> EntityT | None:
        row = self.session.get(self.model, entity_id)
        return self._to_entity(row) if row is not None else None

    def list(self, *, offset: int = 0, limit: int | None = None) -> list[EntityT]:
        if offset < 0 or (limit is not None and limit < 0):
            raise ValueError("Pagination values must be non-negative")
        statement = select(self.model).order_by(self.model.id).offset(offset).limit(limit)
        return [self._to_entity(row) for row in self.session.scalars(statement)]

    def get_many(self, entity_ids: Iterable[UUID]) -> list[EntityT]:
        ids = frozenset(entity_ids)
        if not ids:
            return []
        statement = select(self.model).where(self.model.id.in_(ids)).order_by(self.model.id)
        return [self._to_entity(row) for row in self.session.scalars(statement)]

    def exists(self, entity_id: UUID) -> bool:
        statement = select(self.model.id).where(self.model.id == entity_id).exists()
        return bool(self.session.scalar(select(statement)))

    def count(self) -> int:
        return self.session.execute(select(func.count()).select_from(self.model)).scalar_one()

    def update(self, entity: EntityT) -> None:
        row = self.session.get(
            self.model,
            entity.id,
            populate_existing=True,
            with_for_update={"of": self.model},
        )
        if row is None:
            raise EntityNotFound(entity.id)
        self._apply(row, entity)
        self.session.flush()

    def delete(self, entity_id: UUID) -> None:
        row = self.session.get(self.model, entity_id)
        if row is not None:
            self.session.delete(row)
            self.session.flush()
