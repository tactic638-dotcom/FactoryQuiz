from typing import Annotated
from hmac import compare_digest
import os

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field, SecretStr

from app.domain.entities import User
from app.application.services.registration import RegistrationRole
from app.infrastructure.repositories.credentials import CredentialsRepository
from app.infrastructure.repositories.role import RoleRepository
from app.infrastructure.security import passwords
from app.presentation.dependencies import DbSession
from app.presentation.schemas import RequestBody
from app.presentation.security import CurrentUser, is_admin, unauthorized
from app.presentation.services import Registration

router = APIRouter(prefix="/auth", tags=["auth"])
DUMMY_HASH = passwords.hash("invalid login placeholder")


class CredentialsBody(RequestBody):
    username: Annotated[str, Field(min_length=1, max_length=255)]
    password: Annotated[SecretStr, Field(min_length=1, max_length=128)]


class RegisterBody(CredentialsBody):
    role: RegistrationRole = "user"
    invite_code: Annotated[SecretStr, Field(max_length=256)] | None = None


@router.post("/register", status_code=201)
def register(body: RegisterBody, service: Registration) -> User:
    if body.role == "admin":
        configured = os.getenv("ADMIN_REGISTRATION_INVITE", "")
        supplied = body.invite_code.get_secret_value() if body.invite_code else ""
        if not configured or not compare_digest(configured.encode(), supplied.encode()):
            raise HTTPException(403, "Для регистрации администратора нужен действующий код приглашения.")
    return service.register(body.username, body.password.get_secret_value(), body.role)


@router.post("/login")
def login(body: CredentialsBody, request: Request, session: DbSession) -> dict[str, str]:
    record = CredentialsRepository(session).find(body.username.strip())
    password_hash = record[1] if record is not None else DUMMY_HASH
    valid = passwords.verify(body.password.get_secret_value(), password_hash)
    if record is None or not valid:
        raise unauthorized()
    return {"access_token": request.app.state.tokens.issue(record[0]), "token_type": "bearer"}


class AccountResponse(BaseModel):
    username: str
    is_admin: bool


@router.get("/me")
def get_account(user: CurrentUser, session: DbSession) -> AccountResponse:
    return AccountResponse(username=user.username, is_admin=is_admin(user, RoleRepository(session)))
