from uuid import UUID

from huey import crontab

from app.ingestion.processing import claim_dispatch, pending_snapshots, release_dispatch
from app.jobs.process_snapshot import process_snapshot
from app.jobs.queue import huey


def enqueue_processing(snapshot_id: UUID) -> None:
    claimed_until = claim_dispatch(snapshot_id)
    if claimed_until is None:
        return
    try:
        process_snapshot(str(snapshot_id))
    except Exception:
        release_dispatch(snapshot_id, claimed_until)
        raise


@huey.periodic_task(crontab())
def dispatch_pending_snapshots() -> None:
    for snapshot_id in pending_snapshots(limit=100):
        enqueue_processing(snapshot_id)
