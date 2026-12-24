from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request
from pydantic import Field

from app.application.services.assessment_authoring import AssessmentAuthoringService, AuthoringForbidden, AuthoringUserNotFound
from app.application.services.published_assessment_editor import PublishedAssessmentEditor, PublishedEdit
from app.domain.entities.published_draft import Kind
from app.domain.entities import Poll, Quiz
from app.presentation.schemas import RequestBody
from app.presentation.security import AuthenticatedUserId, unauthorized

router = APIRouter(prefix="/admin/assessments", tags=["admin"])


class AssessmentBody(RequestBody):
    kind: Literal["quiz", "poll"]
    title: Annotated[str, Field(min_length=1, max_length=255)]
    questions: Annotated[
        list[Annotated[str, Field(min_length=1, max_length=4000)]], Field(min_length=1, max_length=30)
    ]


@router.post("", status_code=201)
def create_assessment(body: AssessmentBody, request: Request, actor_id: AuthenticatedUserId) -> Quiz | Poll:
    service = AssessmentAuthoringService(request.app.state.db.unit_of_work())
    try:
        return service.create(body.kind, body.title, body.questions, actor_id=actor_id)
    except AuthoringUserNotFound:
        raise unauthorized() from None
    except AuthoringForbidden:
        raise HTTPException(403, "Insufficient permissions") from None


@router.get("/{kind}/{assessment_id}")
def get_published(kind: Kind, assessment_id: UUID, request: Request, actor_id: AuthenticatedUserId) -> dict:
    return edit_published(kind, assessment_id, request, actor_id)


@router.get("/{kind}/{assessment_id}/versions")
def get_versions(kind: Kind, assessment_id: UUID, request: Request, actor_id: AuthenticatedUserId) -> list[dict]:
    try:
        return PublishedAssessmentEditor(request.app.state.db.unit_of_work()).versions(kind, assessment_id, actor_id)
    except AuthoringUserNotFound:
        raise unauthorized() from None
    except AuthoringForbidden:
        raise HTTPException(403, "Insufficient permissions") from None


@router.post("/{kind}/{assessment_id}")
def save_published(
    kind: Kind, assessment_id: UUID, body: PublishedEdit, request: Request, actor_id: AuthenticatedUserId
) -> dict:
    return edit_published(kind, assessment_id, request, actor_id, body)


@router.post("/{kind}/{assessment_id}/versions/{number}/restore", status_code=201)
def restore_version(kind: Kind, assessment_id: UUID, number: int,
                    request: Request, actor_id: AuthenticatedUserId) -> dict:
    return edit_published(kind, assessment_id, request, actor_id, restore_number=number)


def edit_published(
    kind: Kind, assessment_id: UUID, request: Request, actor_id: UUID, body: PublishedEdit | None = None,
    *, restore_number: int | None = None,
) -> dict:
    try:
        return PublishedAssessmentEditor(request.app.state.db.unit_of_work()).execute(
            kind, assessment_id, actor_id, body, restore_number=restore_number
        )
    except AuthoringUserNotFound:
        raise unauthorized() from None
    except AuthoringForbidden:
        raise HTTPException(403, "Insufficient permissions") from None
