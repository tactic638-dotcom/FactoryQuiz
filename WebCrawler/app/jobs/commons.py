import os
import time
from dataclasses import asdict
from math import ceil

from botocore.exceptions import BotoCoreError, ClientError
from sqlalchemy.exc import SQLAlchemyError

from app.parsing.commons import GALLERY_URL, GalleryPhoto
from app.services.articles import ArticleStorageUnavailable
from app.services.commons import discover, import_photo
from app.worker import leases, register_job, runner, settings


@register_job
def crawl_commons_photo(
    file: str, species: str, caption: str, alternatives: list[str], topic: str | None = None,
) -> None:
    def process() -> None:
        try:
            import_photo(file, species, caption, alternatives, topic)
        except (BotoCoreError, ClientError, SQLAlchemyError) as error:
            raise ArticleStorageUnavailable("Could not index Wikimedia image") from error

    runner.run(
        f"commons-file:{file}", GALLERY_URL, process, lambda _: None,
        lambda delay: crawl_commons_photo.schedule(args=(file, species, caption, alternatives, topic), delay=delay),
    )


@register_job
def crawl_commons_gallery(batch: int = 0) -> None:
    def enqueue(photos: list[GalleryPhoto]) -> None:
        if len(photos) < 4:
            raise ValueError("Wikimedia gallery has fewer than four species")
        names = [photo.species for photo in photos]
        limit = min(50, max(1, int(os.getenv("CRAWLER_COMMONS_LIMIT", "12"))))
        offset = batch % ceil(len(photos) / limit) * limit
        for index, photo in enumerate(photos[offset:offset + limit], start=offset):
            alternatives = (names[index + 1:] + names[:index])[:3]
            crawl_commons_photo(**asdict(photo), alternatives=alternatives)

    runner.run("commons-gallery", GALLERY_URL, discover, enqueue,
               lambda delay: crawl_commons_gallery.schedule(args=(batch,), delay=delay))


def enqueue_commons_if_due() -> None:
    interval = settings.interval_seconds
    key = f"commons-gallery-schedule:{interval}"
    claim = leases.claim(key, interval)
    if claim is not None:
        try:
            crawl_commons_gallery(int(time.time() // interval))
        except Exception:
            leases.release(key, claim)
            raise


enqueue_commons_if_due = register_job(enqueue_commons_if_due, periodic=True)
