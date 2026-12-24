import os
from collections.abc import Iterator
from functools import lru_cache
from typing import Annotated

from fastapi import Depends
from sqlalchemy import create_engine, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.models import Base, RawSnapshot, SnapshotProcessing


@lru_cache(maxsize=1)
def engine() -> Engine:
    return create_engine(os.environ["CONTENT_DATABASE_URL"], pool_pre_ping=True)


def get_session() -> Iterator[Session]:
    with Session(engine()) as session, session.begin():
        yield session


DbSession = Annotated[Session, Depends(get_session, scope="function")]


def initialize() -> None:
    with engine().begin() as connection:
        connection.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        Base.metadata.create_all(connection)
        connection.execute(text(
            "ALTER TABLE article_chunks ADD COLUMN IF NOT EXISTS section_index integer, "
            "ADD COLUMN IF NOT EXISTS section_heading text"
        ))
        connection.execute(text(
            "ALTER TABLE snapshot_processing ADD COLUMN IF NOT EXISTS "
            "source_version_id uuid REFERENCES source_versions(id), "
            "ADD COLUMN IF NOT EXISTS normalized_at timestamptz, "
            "ADD COLUMN IF NOT EXISTS next_dispatch_at timestamptz, "
            "ADD COLUMN IF NOT EXISTS drafts_requested boolean NOT NULL DEFAULT false, "
            "ADD COLUMN IF NOT EXISTS drafts_finished_at timestamptz, "
            "ADD COLUMN IF NOT EXISTS quiz_generation_error text"
        ))
        connection.execute(text(
            "CREATE INDEX IF NOT EXISTS ix_snapshot_processing_normalized_at "
            "ON snapshot_processing (normalized_at)"
        ))
        dimensions = connection.scalar(text(
            "SELECT atttypmod FROM pg_attribute "
            "WHERE attrelid = 'article_chunks'::regclass AND attname = 'embedding'"
        ))
        if dimensions != -1:
            connection.execute(text("ALTER TABLE article_chunks ALTER COLUMN embedding TYPE vector"))
        connection.execute(
            insert(SnapshotProcessing).from_select(
                [SnapshotProcessing.snapshot_id], select(RawSnapshot.id)
            ).on_conflict_do_nothing(index_elements=[SnapshotProcessing.snapshot_id])
        )


if __name__ == "__main__":
    initialize()
