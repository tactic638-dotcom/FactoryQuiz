import os
import logging
from uuid import UUID

import httpx
from huey import crontab
from sqlalchemy.orm import Session

from app.database import engine
from app.ingestion.commons import import_image
from app.jobs.queue import huey
from app.photo_quizzes import assemble_photo_quizzes

logger = logging.getLogger(__name__)


@huey.task(retries=3, retry_delay=300)
def import_commons_image(image_id: str, object_key: str) -> None:
    import_image(UUID(image_id), object_key)


@huey.task(retries=3, retry_delay=300)
def scan_commons_images(after: str | None = None) -> None:
    crawler = os.getenv("CONTENT_CRAWLER_URL", "http://127.0.0.1:8001").rstrip("/")
    params = {"limit": 50}
    if after is not None:
        params["after"] = after
    response = httpx.get(f"{crawler}/commons-images/keys", params=params, timeout=12)
    response.raise_for_status()
    rows = response.json()
    for row in rows:
        import_commons_image(row["id"], row["object_key"])
    if len(rows) == 50:
        scan_commons_images(rows[-1]["id"])
    else:
        assemble_commons_drafts()


@huey.task(retries=3, retry_delay=300)
def assemble_commons_drafts() -> None:
    with Session(engine()) as session, session.begin():
        drafts = assemble_photo_quizzes(session)
    logger.info("Wikimedia photo collections assembled count=%d drafts=%s", len(drafts), drafts)


@huey.periodic_task(crontab(minute="*/5"))
def schedule_commons_import() -> None:
    scan_commons_images()
