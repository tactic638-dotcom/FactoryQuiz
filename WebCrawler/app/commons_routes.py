from typing import Annotated
from uuid import UUID

from botocore.exceptions import BotoCoreError, ClientError
from fastapi import APIRouter, HTTPException, Query, Response
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.parsing.commons import RASTER_TYPES
from app.services.articles import get_article_service
from app.services.commons import MAX_IMAGE_BYTES
from app.storage.database import get_engine
from app.storage.models import CommonsImage

router = APIRouter(prefix="/commons-images", tags=["image sources"])


class ImageKey(BaseModel):
    id: UUID
    object_key: str


@router.get("/keys", response_model=list[ImageKey])
def keys(after: UUID | None = None, limit: Annotated[int, Query(ge=1, le=100)] = 50):
    query = select(CommonsImage).order_by(CommonsImage.id).limit(limit)
    if after is not None:
        query = query.where(CommonsImage.id > after)
    with Session(get_engine()) as session:
        return [ImageKey(id=row.id, object_key=row.object_key) for row in session.scalars(query)]


@router.get("/{image_id}/photo")
def photo(image_id: UUID) -> Response:
    with Session(get_engine()) as session:
        if session.get(CommonsImage, image_id) is None:
            raise HTTPException(404, "Image not found")
    store = get_article_service().objects
    try:
        item = store.client.get_object(Bucket=store.bucket, Key=f"wikimedia/images/{image_id}/photo")
        with item["Body"] as stream:
            if item["ContentType"] not in RASTER_TYPES or item["ContentLength"] > MAX_IMAGE_BYTES:
                raise HTTPException(503, "Image format unavailable")
            body = stream.read(MAX_IMAGE_BYTES + 1)
            if not body or len(body) > MAX_IMAGE_BYTES:
                raise HTTPException(503, "Image content unavailable")
    except (BotoCoreError, ClientError):
        raise HTTPException(503, "Image storage unavailable") from None
    return Response(body, media_type=item["ContentType"], headers={
        "Cache-Control": "public, max-age=86400", "X-Content-Type-Options": "nosniff",
    })
