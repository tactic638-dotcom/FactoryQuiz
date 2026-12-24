from typing import Annotated
from uuid import UUID

import jwt
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.application.services.access import has_admin_role
from app.domain.entities import User
from app.infrastructure.repositories.role import RoleRepository
from app.infrastructure.repositories.user import UserRepository
from app.presentation.dependencies import DbSession

bearer = HTTPBearer(auto_error=False)


def unauthorized() -> HTTPException:
    return HTTPException(401, "Invalid authentication credentials", headers={"WWW-Authenticate": "Bearer"})


def authenticated_user_id(
    request: Request,
    credential: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> UUID:
    if credential is None:
        raise unauthorized()
    try:
        return request.app.state.tokens.read(credential.credentials)
    except (jwt.InvalidTokenError, ValueError):
        raise unauthorized() from None

AuthenticatedUserId = Annotated[UUID, Depends(authenticated_user_id)]


def current_user(user_id: AuthenticatedUserId, session: DbSession) -> User:
    user = UserRepository(session).get(user_id)
    if user is None:
        raise unauthorized()
    return user


CurrentUser = Annotated[User, Depends(current_user)]


def is_admin(user: User, roles: RoleRepository) -> bool:
    return has_admin_role(roles.get_many(user.role_ids))
