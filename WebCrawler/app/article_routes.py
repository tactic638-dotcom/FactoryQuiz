from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Path, Query
from pydantic import BaseModel, ConfigDict

from app.services.articles import ArticleDocument, ArticleNotFound, ArticleStorageUnavailable, get_article_service

router = APIRouter(prefix="/articles", tags=["articles"])


class ArticleKey(BaseModel):
    id: int
    object_key: str


class ArticleKeyPage(BaseModel):
    items: list[ArticleKey]
    next_after_id: int | None


@router.get("/keys")
def list_article_keys(
    after_id: Annotated[int, Query(ge=0, le=2**63 - 1)] = 0,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
) -> ArticleKeyPage:
    try:
        rows = get_article_service().list_keys(after_id, limit + 1)
    except ArticleStorageUnavailable:
        raise HTTPException(503, "Article index is unavailable") from None
    return ArticleKeyPage(
        items=[ArticleKey(id=article_id, object_key=key) for article_id, key in rows[:limit]],
        next_after_id=rows[limit - 1][0] if len(rows) > limit else None,
    )


class PopularArticle(ArticleKey):
    model_config = ConfigDict(from_attributes=True)

    views: int | None
    positive_votes: int | None
    popularity_measured_at: datetime | None


@router.get("/popular", response_model=list[PopularArticle])
def list_popular_articles(
    sort_by: Literal["views", "positive_votes"] = "views",
    limit: Annotated[int, Query(ge=1, le=200)] = 20,
):
    try:
        return get_article_service().popular(sort_by, limit)
    except ArticleStorageUnavailable:
        raise HTTPException(503, "Article index is unavailable") from None


@router.get("/{article_id}", response_model_exclude_none=True)
def get_article(article_id: Annotated[int, Path(gt=0, le=2**63 - 1)]) -> ArticleDocument:
    try:
        return get_article_service().get(article_id)
    except ArticleNotFound:
        raise HTTPException(404, "Article not found") from None
    except ArticleStorageUnavailable:
        raise HTTPException(503, "Article storage is unavailable") from None
