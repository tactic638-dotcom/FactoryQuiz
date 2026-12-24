from uuid import UUID

from fastapi import APIRouter, Response, status

from app.domain.entities import PollQuestion
from app.presentation.security import AuthenticatedUserId
from app.presentation.services import PollQuestionOperations
from app.presentation.schemas import PollQuestionBody

router = APIRouter(prefix="/poll-questions", tags=["poll-questions"])


@router.post("", status_code=status.HTTP_201_CREATED)
def create_poll_question(body: PollQuestionBody, actor_id: AuthenticatedUserId, service: PollQuestionOperations) -> PollQuestion:
    return service.create_poll_question(actor_id, **body.model_dump())


@router.get("")
def list_poll_questions(actor_id: AuthenticatedUserId, service: PollQuestionOperations) -> list[PollQuestion]:
    return service.list_poll_questions(actor_id)


@router.get("/{entity_id}")
def get_poll_question(entity_id: UUID, actor_id: AuthenticatedUserId, service: PollQuestionOperations) -> PollQuestion:
    return service.get_poll_question(actor_id, entity_id)


@router.put("/{entity_id}")
def update_poll_question(entity_id: UUID, body: PollQuestionBody, actor_id: AuthenticatedUserId, service: PollQuestionOperations) -> PollQuestion:
    return service.update_poll_question(actor_id, entity_id, **body.model_dump())


@router.delete("/{entity_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_poll_question(entity_id: UUID, actor_id: AuthenticatedUserId, service: PollQuestionOperations) -> Response:
    service.delete_poll_question(actor_id, entity_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
