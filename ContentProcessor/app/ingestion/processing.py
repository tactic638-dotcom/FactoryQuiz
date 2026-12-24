from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy import and_, func, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session
from sqlalchemy.sql.elements import ColumnElement

from app.database import engine
from app.models import SnapshotProcessing


def request_processing(session: Session, snapshot_id: UUID, *, drafts: bool = False) -> None:
    session.execute(
        insert(SnapshotProcessing).values(snapshot_id=snapshot_id, drafts_requested=drafts).on_conflict_do_nothing(
            index_elements=[SnapshotProcessing.snapshot_id]
        )
    )

    if drafts:
        session.execute(
            update(SnapshotProcessing)
            .where(SnapshotProcessing.snapshot_id == snapshot_id)
            .values(drafts_requested=True)
        )


def has_pending_work() -> ColumnElement[bool]:
    return or_(
        SnapshotProcessing.normalized_at.is_(None),
        and_(SnapshotProcessing.drafts_requested.is_(True), SnapshotProcessing.drafts_finished_at.is_(None)),
    )


def dispatch_due() -> ColumnElement[bool]:
    return or_(
        SnapshotProcessing.next_dispatch_at.is_(None),
        SnapshotProcessing.next_dispatch_at <= func.now(),
    )


def claim_dispatch(snapshot_id: UUID) -> datetime | None:
    statement = (
        update(SnapshotProcessing)
        .where(
            SnapshotProcessing.snapshot_id == snapshot_id,
            has_pending_work(),
            dispatch_due(),
        )
        .values(next_dispatch_at=func.now() + timedelta(minutes=20))
        .returning(SnapshotProcessing.next_dispatch_at)
    )
    with Session(engine()) as session, session.begin():
        return session.scalar(statement)


def release_dispatch(snapshot_id: UUID, claimed_until: datetime) -> None:
    with Session(engine()) as session, session.begin():
        session.execute(
            update(SnapshotProcessing)
            .where(
                SnapshotProcessing.snapshot_id == snapshot_id,
                SnapshotProcessing.next_dispatch_at == claimed_until,
            )
            .values(next_dispatch_at=None)
        )


def pending_snapshots(limit: int) -> list[UUID]:
    statement = (
        select(SnapshotProcessing.snapshot_id)
        .where(has_pending_work(), dispatch_due())
        .order_by(SnapshotProcessing.requested_at, SnapshotProcessing.snapshot_id)
        .limit(limit)
    )
    with Session(engine()) as session:
        return list(session.scalars(statement))

