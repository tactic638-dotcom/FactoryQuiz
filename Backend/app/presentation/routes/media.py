import os
from uuid import UUID

import httpx
from fastapi import APIRouter, HTTPException, Response

router = APIRouter(prefix="/media", tags=["media"])


@router.get("/{image_id}")
def get_image(image_id: UUID) -> Response:
    crawler = os.getenv("WEB_CRAWLER_URL", "http://127.0.0.1:8001").rstrip("/")
    try:
        with httpx.stream("GET", f"{crawler}/commons-images/{image_id}/photo", timeout=12) as upstream:
            if upstream.status_code == 404:
                raise HTTPException(404, "Image not found")
            upstream.raise_for_status()
            media_type = upstream.headers.get("content-type")
            if media_type not in {"image/jpeg", "image/png", "image/webp"}:
                raise HTTPException(502, "Unsupported image response")
            body = bytearray()
            for chunk in upstream.iter_bytes(chunk_size=65536):
                if len(body) + len(chunk) > 5 * 1024 * 1024:
                    raise HTTPException(502, "Image response too large")
                body.extend(chunk)
            return Response(bytes(body), media_type=media_type, headers={
                "Cache-Control": "public, max-age=86400", "X-Content-Type-Options": "nosniff",
            })
    except httpx.HTTPError:
        raise HTTPException(502, "Image source unavailable") from None
