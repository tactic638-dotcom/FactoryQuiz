import logging
import os
from pathlib import Path

from huey import SqliteHuey, crontab

from app.application.services.draft_publishing import DraftPublishingService
from app.domain.errors import InvalidEntity
from app.infrastructure.content_processor import ContentProcessorClient
from app.infrastructure.db_context import DbContext

logger = logging.getLogger(__name__)
default = Path(__file__).resolve().parents[2] / "data" / "draft-publication.sqlite3"
path = Path(os.getenv("BACKEND_DRAFT_QUEUE_PATH", str(default)))
path.parent.mkdir(parents=True, exist_ok=True)
huey = SqliteHuey("backend-drafts", filename=str(path), results=False)


@huey.task(retries=3, retry_delay=300)
def publish_popular_polls() -> None:
    client = ContentProcessorClient(os.getenv("CONTENT_PROCESSOR_URL", "http://127.0.0.1:8002"))
    db = DbContext.from_env()
    try:
        service = DraftPublishingService(db.unit_of_work())
        published = 0
        for draft in client.list(popular_polls=True):
            if draft.kind != "poll":
                continue
            try:
                _, created = service.publish(draft)
            except InvalidEntity as error:
                logger.warning("Poll draft %s skipped: %s", draft.id, error)
                continue
            published += int(created)
            if created:
                logger.info("Ranked poll published draft_id=%s version_id=%s", draft.id, draft.source_version_id)
            if published == 5:
                break
        logger.info("Ranked poll publication finished created=%s", published)
    finally:
        db.close()


@huey.periodic_task(crontab(minute="0"))
def schedule_popular_polls() -> None:
    publish_popular_polls()
