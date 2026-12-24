from uuid import UUID

from fastapi import APIRouter, Response, status

from app.domain.entities import Role
from app.presentation.security import AuthenticatedUserId
from app.presentation.services import RoleOperations
from app.presentation.schemas import RoleBody

router = APIRouter(prefix="/roles", tags=["roles"])


@router.post("", status_code=status.HTTP_201_CREATED)
def create_role(body: RoleBody, actor_id: AuthenticatedUserId, service: RoleOperations) -> Role:
    return service.create_role(actor_id, **body.model_dump())


@router.get("")
def list_roles(actor_id: AuthenticatedUserId, service: RoleOperations) -> list[Role]:
    return service.list_roles(actor_id)


@router.get("/{entity_id}")
def get_role(entity_id: UUID, actor_id: AuthenticatedUserId, service: RoleOperations) -> Role:
    return service.get_role(actor_id, entity_id)


@router.put("/{entity_id}")
def update_role(entity_id: UUID, body: RoleBody, actor_id: AuthenticatedUserId, service: RoleOperations) -> Role:
    return service.update_role(actor_id, entity_id, **body.model_dump())


@router.delete("/{entity_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_role(entity_id: UUID, actor_id: AuthenticatedUserId, service: RoleOperations) -> Response:
    service.delete_role(actor_id, entity_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
