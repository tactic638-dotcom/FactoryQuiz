from uuid import UUID

from fastapi import APIRouter, Response, status

from app.domain.entities import Poll, PollQuestion
from app.presentation.security import AuthenticatedUserId
from app.presentation.services import PollOperations
from app.presentation.schemas import PollBody

router = APIRouter(prefix="/polls", tags=["polls"])


@router.post("", status_code=status.HTTP_201_CREATED)
def create_poll(body: PollBody, actor_id: AuthenticatedUserId, service: PollOperations) -> Poll:
    return service.create_poll(actor_id, **body.model_dump())


@router.get("")
def list_polls(actor_id: AuthenticatedUserId, service: PollOperations) -> list[Poll]:
    return service.list_polls(actor_id)


@router.get("/{entity_id}")
def get_poll(entity_id: UUID, actor_id: AuthenticatedUserId, service: PollOperations) -> Poll:
    return service.get_poll(actor_id, entity_id)


@router.put("/{entity_id}")
def update_poll(entity_id: UUID, body: PollBody, actor_id: AuthenticatedUserId, service: PollOperations) -> Poll:
    return service.update_poll(actor_id, entity_id, **body.model_dump())


@router.delete("/{entity_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_poll(entity_id: UUID, actor_id: AuthenticatedUserId, service: PollOperations) -> Response:
    service.delete_poll(actor_id, entity_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{entity_id}/questions")
def list_poll_questions(entity_id: UUID, actor_id: AuthenticatedUserId, service: PollOperations) -> list[PollQuestion]:
    return service.list_poll_questions(actor_id, entity_id)
