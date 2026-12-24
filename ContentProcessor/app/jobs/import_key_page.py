from app.ingestion.service import importer
from app.jobs.import_snapshot import import_snapshot
from app.jobs.queue import huey


@huey.task(retries=3, retry_delay=300)
def import_key_page(after_id: int = 0) -> None:
    service = importer()
    page = service.crawler.get_keys(after_id)
    known = service.repository.existing_keys(
        service.storage.bucket, [item.object_key for item in page.items]
    )
    for item in page.items:
        if item.object_key not in known:
            import_snapshot(item.id, item.object_key)
    if page.next_after_id is not None:
        import_key_page(page.next_after_id)
