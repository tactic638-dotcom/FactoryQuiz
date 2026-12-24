import logging
import os
from typing import Literal
from functools import lru_cache

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError
from pydantic import BaseModel, ConfigDict
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import sessionmaker

from app.models import Article
from app.services.s3 import S3ArticleStorage
from app.storage.article_index import ArticleIndexRepository
from app.storage.database import get_engine
from app.storage.models import ArticleIndex


logger = logging.getLogger(__name__)


class ArticleNotFound(LookupError):
    pass


class ArticleStorageUnavailable(RuntimeError):
    pass


class ArticleDocument(BaseModel):
    model_config = ConfigDict(strict=True)

    id: int
    url: str
    title: str
    published_at: str
    text: str
    sections: list[dict[str, str]] | None = None


class ArticleService:
    def __init__(self, index: ArticleIndexRepository, objects: S3ArticleStorage):
        self.index = index
        self.objects = objects

    def contains(self, article_id: int) -> bool:
        try:
            return self.index.get_key(article_id) is not None
        except SQLAlchemyError as error:
            raise ArticleStorageUnavailable("Article index unavailable") from error

    def list_keys(self, after_id: int, limit: int) -> list[tuple[int, str]]:
        try:
            return self.index.list_keys(after_id, limit)
        except SQLAlchemyError as error:
            raise ArticleStorageUnavailable("Article index unavailable") from error

    def popular(self, sort_by: Literal["views", "positive_votes"], limit: int) -> list[ArticleIndex]:
        try:
            return self.index.popular(sort_by, limit)
        except SQLAlchemyError as error:
            raise ArticleStorageUnavailable("Article index unavailable") from error

    def known_ids(self, article_ids: list[int]) -> set[int]:
        try:
            return self.index.known_ids(article_ids)
        except SQLAlchemyError as error:
            raise ArticleStorageUnavailable("Article index unavailable") from error

    def save(self, article: Article) -> None:
        article_id = article.link.id
        key = f"habr-career/articles/{article_id}.json"
        try:
            self.objects.put(key, {
                "id": article_id,
                "url": article.link.url,
                "title": article.title,
                "published_at": article.published_at,
                "text": article.text,
                "sections": article.sections,
            })
            # Publish the index only once S3 has accepted the JSON.
            self.index.add(article_id, key, article.views, article.positive_votes)
            logger.info("Article indexed id=%s bucket=%s key=%s", article_id, self.objects.bucket, key)
        except (BotoCoreError, ClientError, SQLAlchemyError) as error:
            raise ArticleStorageUnavailable("Could not save article") from error

    def get(self, article_id: int) -> ArticleDocument:
        try:
            key = self.index.get_key(article_id)
            if key is None:
                raise ArticleNotFound(article_id)
            document = ArticleDocument.model_validate(self.objects.get(key))
            if document.id != article_id:
                raise ValueError("S3 object does not match article index")
            return document
        except (BotoCoreError, ClientError, SQLAlchemyError, ValueError) as error:
            raise ArticleStorageUnavailable("Could not read article") from error


@lru_cache(maxsize=1)
def get_article_service() -> ArticleService:
    client = boto3.client(
        "s3",
        endpoint_url=os.getenv("CRAWLER_S3_ENDPOINT", "http://127.0.0.1:9000"),
        aws_access_key_id=os.environ["CRAWLER_S3_ACCESS_KEY"],
        aws_secret_access_key=os.environ["CRAWLER_S3_SECRET_KEY"],
        region_name="us-east-1",
        config=Config(
            s3={"addressing_style": "path"},
            connect_timeout=5,
            read_timeout=10,
            retries={"total_max_attempts": 2},
        ),
    )
    index = ArticleIndexRepository(sessionmaker(get_engine()))
    return ArticleService(index, S3ArticleStorage(client, os.getenv("CRAWLER_S3_BUCKET", "factoryquiz")))
