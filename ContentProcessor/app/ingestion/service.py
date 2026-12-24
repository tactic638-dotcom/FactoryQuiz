import logging
import os
from functools import lru_cache
from uuid import UUID

import boto3
from botocore.config import Config
from sqlalchemy.orm import sessionmaker

from app.database import engine
from app.ingestion.crawler_client import CrawlerClient
from app.ingestion.repository import SnapshotRepository
from app.ingestion.snapshot_storage import SnapshotStorage


logger = logging.getLogger(__name__)


class SnapshotImporter:
    def __init__(self, crawler: CrawlerClient, storage: SnapshotStorage, repository: SnapshotRepository):
        self.crawler = crawler
        self.storage = storage
        self.repository = repository

    def import_snapshot(self, article_id: int, object_key: str, *, drafts: bool = False) -> UUID:
        bucket = self.storage.bucket
        existing = self.repository.request_existing(bucket, object_key, drafts=drafts)
        if existing is not None:
            return existing
        payload = self.storage.read(article_id, object_key)
        snapshot_id = self.repository.insert(bucket, object_key, article_id, payload, drafts=drafts)
        logger.info("Snapshot imported id=%s article_id=%s key=%s", snapshot_id, article_id, object_key)
        return snapshot_id


@lru_cache(maxsize=1)
def importer() -> SnapshotImporter:
    crawler = CrawlerClient(os.getenv("CONTENT_CRAWLER_URL", "http://127.0.0.1:8001"))
    s3 = boto3.client(
        "s3",
        endpoint_url=os.getenv("CONTENT_S3_ENDPOINT", "http://127.0.0.1:9000"),
        aws_access_key_id=os.environ["CONTENT_S3_ACCESS_KEY"],
        aws_secret_access_key=os.environ["CONTENT_S3_SECRET_KEY"],
        region_name="us-east-1",
        config=Config(
            s3={"addressing_style": "path"},
            connect_timeout=5,
            read_timeout=15,
            retries={"total_max_attempts": 2},
        ),
    )
    bucket = os.getenv("CONTENT_S3_BUCKET", "factoryquiz")
    return SnapshotImporter(crawler, SnapshotStorage(s3, bucket), SnapshotRepository(sessionmaker(engine())))
