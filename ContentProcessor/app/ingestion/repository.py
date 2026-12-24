from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, sessionmaker

from app.ingestion.processing import request_processing
from app.models import RawSnapshot


class SnapshotRepository:
    def __init__(self, sessions: sessionmaker[Session]):
        self.sessions = sessions

    def existing_keys(self, bucket: str, keys: list[str]) -> set[str]:
        if not keys:
            return set()
        query = select(RawSnapshot.object_key).where(
            RawSnapshot.bucket == bucket, RawSnapshot.object_key.in_(keys)
        )
        with self.sessions() as session:
            return set(session.scalars(query))

    def request_existing(self, bucket: str, key: str, *, drafts: bool) -> UUID | None:
        with self.sessions.begin() as session:
            snapshot_id = session.scalar(
                select(RawSnapshot.id).where(RawSnapshot.bucket == bucket, RawSnapshot.object_key == key)
            )
            if snapshot_id is not None:
                request_processing(session, snapshot_id, drafts=drafts)
            return snapshot_id

    def insert(self, bucket: str, key: str, article_id: int, payload: dict[str, Any], *, drafts: bool = False) -> UUID:
        statement = insert(RawSnapshot).values(
            bucket=bucket, object_key=key, article_id=article_id, payload=payload
        ).on_conflict_do_nothing(
            index_elements=[RawSnapshot.bucket, RawSnapshot.object_key]
        ).returning(RawSnapshot.id)
        with self.sessions.begin() as session:
            snapshot_id = session.scalar(statement)
            if snapshot_id is None:
                snapshot_id = session.execute(
                    select(RawSnapshot.id).where(RawSnapshot.bucket == bucket, RawSnapshot.object_key == key)
                ).scalar_one()
            request_processing(session, snapshot_id, drafts=drafts)
            return snapshot_id
