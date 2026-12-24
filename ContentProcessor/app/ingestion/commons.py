import json
import logging
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field, HttpUrl
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.database import engine
from app.generation.service import find_draft
from app.ingestion.service import importer
from app.models import Draft, SourceVersion

logger = logging.getLogger(__name__)


class ImageSnapshot(BaseModel):
    id: UUID
    file_id: int
    version: str = Field(pattern=r"^[a-f0-9]{64}$")
    date: datetime
    source_url: HttpUrl
    name: str
    caption: str
    description: str
    author: str
    license: str
    license_url: HttpUrl
    alternatives: list[str] = Field(min_length=3, max_length=3)
    topic: str | None = None


def draft_payload(snapshot: ImageSnapshot) -> dict:
    labels = sorted({snapshot.name, *snapshot.alternatives}, key=str.casefold)
    if len({label.casefold() for label in labels}) != 4:
        raise ValueError("Four different species are required")
    # Keep option IDs independent of correctness and rotate answer positions by image.
    shift = snapshot.id.int % len(labels)
    labels = labels[shift:] + labels[:shift]
    options = [{"id": str(position), "text": label} for position, label in enumerate(labels, 1)]
    return {
        "title": f"Угадайте вид по фотографии · {snapshot.id.hex[:8]}",
        "questions": [{
            "text": "Какой вид изображён на фотографии?",
            "options": options,
            "correct_option_id": next(option["id"] for option in options if option["text"] == snapshot.name),
            "explanation": snapshot.caption,
            "image": {
                "id": str(snapshot.id), "author": snapshot.author, "license": snapshot.license,
                "license_url": str(snapshot.license_url), "source_url": str(snapshot.source_url),
                "caption": snapshot.caption,
                "topic": snapshot.topic or "Животные",
            },
        }],
    }


def import_image(image_id: UUID, object_key: str) -> None:
    if object_key != f"wikimedia/images/{image_id}/snapshot.json":
        raise ValueError("Unexpected Wikimedia key")
    with Session(engine()) as session:
        if find_draft(session, image_id, "quiz") is not None:
            return

    storage = importer().storage
    response = storage.client.get_object(Bucket=storage.bucket, Key=object_key)
    with response["Body"] as stream:
        raw = stream.read(65537)
    if len(raw) > 65536:
        raise ValueError("Image metadata exceeds size limit")
    snapshot = ImageSnapshot.model_validate(json.loads(raw))
    if snapshot.id != image_id:
        raise ValueError("Image ID does not match the snapshot")
    payload = draft_payload(snapshot)
    with Session(engine()) as session, session.begin():
        session.execute(insert(SourceVersion).values(
            id=image_id, source_id=f"wikimedia-commons:{snapshot.file_id}",
            version=snapshot.version, title=snapshot.name, url=str(snapshot.source_url),
            published_at=snapshot.date,
        ).on_conflict_do_nothing(index_elements=[SourceVersion.id]))
        session.execute(select(SourceVersion.id).where(SourceVersion.id == image_id).with_for_update()).scalar_one()
        if find_draft(session, image_id, "quiz") is not None:
            return
        session.add(Draft(source_version_id=image_id, kind="quiz", status="draft", payload=payload))
    logger.info("Wikimedia quiz draft created media_id=%s object_key=%s", image_id, object_key)
