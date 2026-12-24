import logging
from uuid import UUID

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.services.articles import get_article_service
from app.storage.database import get_engine
from app.storage.models import CommonsImage

logger = logging.getLogger(__name__)


def image_exists(image_id: UUID) -> bool:
    with Session(get_engine()) as session:
        return session.get(CommonsImage, image_id) is not None


def save_image(image_id: UUID, payload: dict, image: bytes, content_type: str) -> None:
    storage = get_article_service().objects
    prefix = f"wikimedia/images/{image_id}"
    storage.client.put_object(Bucket=storage.bucket, Key=f"{prefix}/photo", Body=image, ContentType=content_type)
    storage.put(f"{prefix}/snapshot.json", payload)
    with get_engine().begin() as connection:
        connection.execute(insert(CommonsImage).values(id=image_id, object_key=f"{prefix}/snapshot.json")
                           .on_conflict_do_nothing())
    logger.info("Commons image indexed media_id=%s object_key=%s/snapshot.json", image_id, prefix)
