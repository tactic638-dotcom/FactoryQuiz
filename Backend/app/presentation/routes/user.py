from uuid import UUID

from fastapi import APIRouter, Response, status

from app.domain.entities import User
from app.presentation.security import AuthenticatedUserId
from app.presentation.services import UserOperations
from app.presentation.schemas import UserBody

router = APIRouter(prefix="/users", tags=["users"])


@router.post("", status_code=status.HTTP_201_CREATED)
def create_user(body: UserBody, actor_id: AuthenticatedUserId, service: UserOperations) -> User:
    return service.create_user(actor_id, **body.model_dump())


@router.get("")
def list_users(actor_id: AuthenticatedUserId, service: UserOperations) -> list[User]:
    return service.list_users(actor_id)


@router.get("/{entity_id}")
def get_user(entity_id: UUID, actor_id: AuthenticatedUserId, service: UserOperations) -> User:
    return service.get_user(actor_id, entity_id)


@router.put("/{entity_id}")
def update_user(entity_id: UUID, body: UserBody, actor_id: AuthenticatedUserId, service: UserOperations) -> User:
    return service.update_user(actor_id, entity_id, **body.model_dump())


@router.delete("/{entity_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(entity_id: UUID, actor_id: AuthenticatedUserId, service: UserOperations) -> Response:
    service.delete_user(actor_id, entity_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{entity_id}/effective-permissions")
def get_user_effective_permissions(entity_id: UUID, actor_id: AuthenticatedUserId, service: UserOperations) -> list[UUID]:
    return service.get_user_effective_permissions(actor_id, entity_id)
