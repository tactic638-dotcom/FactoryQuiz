import logging
import os
from collections.abc import Iterator
from typing import Annotated
from contextlib import contextmanager
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field, ValidationError

from app.application.services.assessment_authoring import AuthoringForbidden, AuthoringUserNotFound
from app.application.services.draft_publishing import DraftPublishingService
from app.application.services.draft_schemas import DraftPayload, RemoteDraft
from app.domain.entities.published_draft import PublishedDraft
from app.infrastructure.content_processor import (
    ContentProcessorClient, ContentProcessorUnavailable, InvalidPhotoSelection, RemoteDraftNotFound,
)
from app.presentation.security import AuthenticatedUserId, unauthorized

router = APIRouter(prefix="/admin/drafts", tags=["admin"])
logger = logging.getLogger("uvicorn.error").getChild("drafts")


@contextmanager
def admin_errors() -> Iterator[None]:
    try:
        yield
    except AuthoringUserNotFound:
        raise unauthorized() from None
    except AuthoringForbidden:
        raise HTTPException(403, "Insufficient permissions") from None
    except RemoteDraftNotFound:
        raise HTTPException(404, "Draft not found") from None
    except InvalidPhotoSelection as error:
        raise HTTPException(422, str(error)) from None
    except (ContentProcessorUnavailable, ValidationError):
        raise HTTPException(502, "ContentProcessor returned an unavailable or invalid draft") from None


def client() -> ContentProcessorClient:
    return ContentProcessorClient(os.getenv("CONTENT_PROCESSOR_URL", "http://127.0.0.1:8002"))


@router.get("")
def list_drafts(request: Request, actor_id: AuthenticatedUserId) -> list[RemoteDraft]:
    with admin_errors():
        DraftPublishingService(request.app.state.db.unit_of_work()).authorize(actor_id)
        return client().list()


class PhotoSelection(BaseModel):
    image_ids: Annotated[list[UUID], Field(min_length=5, max_length=10)]


@router.get("/photos")
def list_photos(request: Request, actor_id: AuthenticatedUserId) -> list[dict]:
    with admin_errors():
        DraftPublishingService(request.app.state.db.unit_of_work()).authorize(actor_id)
        return client().photos()


@router.post("/photo-quiz")
def create_photo_quiz(body: PhotoSelection, request: Request, actor_id: AuthenticatedUserId) -> RemoteDraft:
    with admin_errors():
        DraftPublishingService(request.app.state.db.unit_of_work()).authorize(actor_id)
        return client().create_photo_quiz(body.image_ids)


@router.get("/{draft_id}")
def get_draft(draft_id: UUID, request: Request, actor_id: AuthenticatedUserId) -> RemoteDraft:
    with admin_errors():
        DraftPublishingService(request.app.state.db.unit_of_work()).authorize(actor_id)
        return client().get(draft_id)


@router.get("/{draft_id}/publication")
def get_publication(draft_id: UUID, request: Request, actor_id: AuthenticatedUserId) -> PublishedDraft | None:
    with admin_errors():
        work = request.app.state.db.unit_of_work()
        DraftPublishingService(work).authorize(actor_id)
        draft = client().get(draft_id)
        with work.transaction():
            return work.draft_publications.find(draft.source_version_id, draft.kind)


@router.post("/{draft_id}/publish", status_code=201)
def publish_draft(
    draft_id: UUID, body: DraftPayload, request: Request, response: Response, actor_id: AuthenticatedUserId,
) -> PublishedDraft:
    with admin_errors():
        service = DraftPublishingService(request.app.state.db.unit_of_work())
        service.authorize(actor_id)
        publication, created = service.publish(client().get(draft_id), actor_id=actor_id, edited=body)
        if not created:
            response.status_code = 200
        logger.info("Draft publication draft_id=%s version_id=%s assessment_id=%s created=%s",
                    draft_id, publication.version_id, publication.assessment_id, created)
        return publication
