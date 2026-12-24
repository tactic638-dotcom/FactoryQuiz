from typing import Literal

import httpx
from pydantic import BaseModel, Field, TypeAdapter


class ArticleKey(BaseModel):
    id: int = Field(gt=0, le=2**63 - 1)
    object_key: str = Field(min_length=1, max_length=512)


class ArticleKeyPage(BaseModel):
    items: list[ArticleKey]
    next_after_id: int | None


class CrawlerClient:
    def __init__(self, base_url: str):
        self.base_url = base_url.rstrip("/")

    def get_keys(self, after_id: int) -> ArticleKeyPage:
        response = httpx.get(
            f"{self.base_url}/articles/keys",
            params={"after_id": after_id, "limit": 100},
            timeout=15,
        )
        response.raise_for_status()
        page = ArticleKeyPage.model_validate(response.json())
        ids = [item.id for item in page.items]
        if ids != sorted(set(ids)) or any(item <= after_id for item in ids):
            raise ValueError("Invalid WebCrawler page order")
        if page.next_after_id is not None and (not ids or page.next_after_id != ids[-1]):
            raise ValueError("Invalid WebCrawler pagination cursor")
        return page

    def get_popular(self, limit: int, sort_by: Literal["views", "positive_votes"]) -> list[ArticleKey]:
        response = httpx.get(
            f"{self.base_url}/articles/popular",
            params={"limit": limit, "sort_by": sort_by},
            timeout=15,
        )
        response.raise_for_status()
        return TypeAdapter(list[ArticleKey]).validate_python(response.json())
