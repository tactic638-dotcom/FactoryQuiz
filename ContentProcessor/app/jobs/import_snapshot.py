from app.ingestion.service import importer
from app.jobs.dispatch_pending_snapshots import enqueue_processing
from app.jobs.queue import huey


@huey.task(retries=3, retry_delay=300)
def import_snapshot(article_id: int, object_key: str, generate_drafts: bool = False) -> None:
    snapshot_id = importer().import_snapshot(article_id, object_key, drafts=generate_drafts)
    enqueue_processing(snapshot_id)
