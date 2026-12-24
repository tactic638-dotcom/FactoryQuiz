import os
from typing import Literal

from huey import crontab

from app.ingestion.service import importer
from app.jobs.import_snapshot import import_snapshot
from app.jobs.queue import huey


@huey.task(retries=3, retry_delay=300)
def import_popular_articles(
    limit: int = 5, sort_by: Literal["views", "positive_votes"] = "views"
) -> None:
    for article in importer().crawler.get_popular(limit, sort_by):
        import_snapshot(article.id, article.object_key, generate_drafts=True)


@huey.periodic_task(crontab(minute="15"))
def schedule_popular_import() -> None:
    if os.getenv("CONTENT_POPULAR_AUTORUN", "1") == "1":
        import_popular_articles()
