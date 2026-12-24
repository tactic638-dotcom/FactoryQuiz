import os
from typing import Annotated, Literal
from uuid import UUID

import httpx
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import case, select

from app.database import DbSession
from app.models import Draft, SourceVersion
from app.schemas import DraftOutput

router = APIRouter(prefix="/draft-catalog", tags=["drafts"])


class CatalogDraft(DraftOutput):
    source_title: str
    source_url: str
    views: int | None = None
    positive_votes: int | None = None


def as_catalog_draft(draft: Draft, source: SourceVersion, metrics: dict | None = None) -> CatalogDraft:
    return CatalogDraft(
        **DraftOutput.model_validate(draft).model_dump(),
        source_title=source.title, source_url=source.url,
        views=metrics.get("views") if metrics else None,
        positive_votes=metrics.get("positive_votes") if metrics else None,
    )


@router.get("", response_model=list[CatalogDraft])
def catalog(
    session: DbSession,
    kind: Literal["quiz", "poll"] | None = None,
    popular: bool = False,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> list[CatalogDraft]:
    query = select(Draft, SourceVersion).join(SourceVersion, Draft.source_version_id == SourceVersion.id)
    query = query.where(Draft.status != "rejected")
    if kind:
        query = query.where(Draft.kind == kind)
    metrics = {}
    if popular:
        url = os.getenv("CONTENT_CRAWLER_URL", "http://127.0.0.1:8001").rstrip("/")
        try:
            response = httpx.get(f"{url}/articles/popular", params={"limit":200}, timeout=8)
            response.raise_for_status()
            metrics = {f"habr-career:{item['id']}":item for item in response.json()}
        except (httpx.HTTPError, ValueError, TypeError, KeyError) as error:
            raise HTTPException(503, "Article ranking unavailable") from error
        if not metrics:
            return []
        rank = case({identity: index for index, identity in enumerate(metrics)}, value=SourceVersion.source_id)
        query = query.where(SourceVersion.source_id.in_(metrics)).order_by(rank)
    query = query.order_by(Draft.created_at.desc(), Draft.id.desc()).limit(limit)
    return [as_catalog_draft(draft, source, metrics.get(source.source_id)) for draft, source in session.execute(query)]


@router.get("/{draft_id}", response_model=CatalogDraft)
def catalog_detail(draft_id: UUID, session: DbSession) -> CatalogDraft:
    query = select(Draft, SourceVersion).join(SourceVersion, Draft.source_version_id == SourceVersion.id)
    row = session.execute(query.where(Draft.id == draft_id)).one_or_none()
    if row is None:
        raise HTTPException(404, "Draft not found")
    return as_catalog_draft(*row)
