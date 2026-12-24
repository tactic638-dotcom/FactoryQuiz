from uuid import UUID

from fastapi import APIRouter, Response, status

from app.domain.entities import Quiz, Question
from app.presentation.security import AuthenticatedUserId
from app.presentation.services import QuizOperations
from app.presentation.schemas import QuizBody

router = APIRouter(prefix="/quizzes", tags=["quizzes"])


@router.post("", status_code=status.HTTP_201_CREATED)
def create_quiz(body: QuizBody, actor_id: AuthenticatedUserId, service: QuizOperations) -> Quiz:
    return service.create_quiz(actor_id, **body.model_dump())


@router.get("")
def list_quizzes(actor_id: AuthenticatedUserId, service: QuizOperations) -> list[Quiz]:
    return service.list_quizzes(actor_id)


@router.get("/{entity_id}")
def get_quiz(entity_id: UUID, actor_id: AuthenticatedUserId, service: QuizOperations) -> Quiz:
    return service.get_quiz(actor_id, entity_id)


@router.put("/{entity_id}")
def update_quiz(entity_id: UUID, body: QuizBody, actor_id: AuthenticatedUserId, service: QuizOperations) -> Quiz:
    return service.update_quiz(actor_id, entity_id, **body.model_dump())


@router.delete("/{entity_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_quiz(entity_id: UUID, actor_id: AuthenticatedUserId, service: QuizOperations) -> Response:
    service.delete_quiz(actor_id, entity_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{entity_id}/questions")
def list_quiz_questions(entity_id: UUID, actor_id: AuthenticatedUserId, service: QuizOperations) -> list[Question]:
    return service.list_quiz_questions(actor_id, entity_id)
