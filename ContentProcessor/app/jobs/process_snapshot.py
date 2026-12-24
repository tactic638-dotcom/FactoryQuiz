from uuid import UUID

from app.generation.snapshot_drafts import generate_requested_drafts
from app.normalization.service import normalize_snapshot
from app.jobs.queue import huey


@huey.task(retries=3, retry_delay=300)
def process_snapshot(snapshot_id: str) -> None:
    identity = UUID(snapshot_id)
    normalize_snapshot(identity)
    generate_requested_drafts(identity)
