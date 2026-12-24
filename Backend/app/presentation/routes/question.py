from uuid import UUID

from fastapi import APIRouter, Response, status

from app.domain.entities import Question
from app.presentation.security import AuthenticatedUserId
from app.presentation.services import QuestionOperations
from app.presentation.schemas import QuestionBody

router = APIRouter(prefix="/questions", tags=["questions"])


@router.post("", status_code=status.HTTP_201_CREATED)
def create_question(body: QuestionBody, actor_id: AuthenticatedUserId, service: QuestionOperations) -> Question:
    return service.create_question(actor_id, **body.model_dump())


@router.get("")
def list_questions(actor_id: AuthenticatedUserId, service: QuestionOperations) -> list[Question]:
    return service.list_questions(actor_id)


@router.get("/{entity_id}")
def get_question(entity_id: UUID, actor_id: AuthenticatedUserId, service: QuestionOperations) -> Question:
    return service.get_question(actor_id, entity_id)


@router.put("/{entity_id}")
def update_question(entity_id: UUID, body: QuestionBody, actor_id: AuthenticatedUserId, service: QuestionOperations) -> Question:
    return service.update_question(actor_id, entity_id, **body.model_dump())


@router.delete("/{entity_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_question(entity_id: UUID, actor_id: AuthenticatedUserId, service: QuestionOperations) -> Response:
    service.delete_question(actor_id, entity_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
