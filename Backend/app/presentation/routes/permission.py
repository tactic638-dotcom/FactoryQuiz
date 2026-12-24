from uuid import UUID

from fastapi import APIRouter, Response, status

from app.domain.entities import Permission
from app.presentation.security import AuthenticatedUserId
from app.presentation.services import PermissionOperations
from app.presentation.schemas import PermissionBody

router = APIRouter(prefix="/permissions", tags=["permissions"])


@router.post("", status_code=status.HTTP_201_CREATED)
def create_permission(body: PermissionBody, actor_id: AuthenticatedUserId, service: PermissionOperations) -> Permission:
    return service.create_permission(actor_id, **body.model_dump())


@router.get("")
def list_permissions(actor_id: AuthenticatedUserId, service: PermissionOperations) -> list[Permission]:
    return service.list_permissions(actor_id)


@router.get("/{entity_id}")
def get_permission(entity_id: UUID, actor_id: AuthenticatedUserId, service: PermissionOperations) -> Permission:
    return service.get_permission(actor_id, entity_id)


@router.put("/{entity_id}")
def update_permission(entity_id: UUID, body: PermissionBody, actor_id: AuthenticatedUserId, service: PermissionOperations) -> Permission:
    return service.update_permission(actor_id, entity_id, **body.model_dump())


@router.delete("/{entity_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_permission(entity_id: UUID, actor_id: AuthenticatedUserId, service: PermissionOperations) -> Response:
    service.delete_permission(actor_id, entity_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
