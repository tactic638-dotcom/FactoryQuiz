from collections.abc import Iterator
from contextlib import contextmanager
import os

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.infrastructure.models import Base
from app.infrastructure.unit_of_work import UnitOfWork


class DbContext:
    def __init__(self, database_url: str):
        self.engine = create_engine(database_url, pool_pre_ping=True)
        self.sessions = sessionmaker(self.engine, close_resets_only=False)

    @classmethod
    def from_env(cls) -> "DbContext":
        return cls(os.environ["DATABASE_URL"])

    def unit_of_work(self) -> UnitOfWork:
        return UnitOfWork(self.sessions)

    @contextmanager
    def transaction(self) -> Iterator[Session]:
        unit = self.unit_of_work()
        with unit.transaction():
            yield unit.session

    def create_schema(self) -> None:
        with self.engine.begin() as connection:
            Base.metadata.create_all(connection)
            for table in ("questions", "poll_questions"):
                connection.execute(text(f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS archived boolean NOT NULL DEFAULT false"))
            connection.execute(text("ALTER TABLE assessment_attempts ADD COLUMN IF NOT EXISTS assessment_snapshot jsonb"))
            connection.execute(text("ALTER TABLE assessment_results ADD COLUMN IF NOT EXISTS version_number integer"))
            connection.execute(text(
                "ALTER TABLE assessment_versions "
                "ADD COLUMN IF NOT EXISTS event_type varchar(32) NOT NULL DEFAULT 'legacy_snapshot', "
                "ADD COLUMN IF NOT EXISTS actor_id uuid, ADD COLUMN IF NOT EXISTS restored_from integer"
            ))

    def close(self) -> None:
        self.engine.dispose()


if __name__ == "__main__":
    context = DbContext.from_env()
    try:
        context.create_schema()
    finally:
        context.close()
