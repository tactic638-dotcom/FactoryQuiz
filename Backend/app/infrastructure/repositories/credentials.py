from uuid import UUID

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.domain.errors import EntityNotFound
from app.domain.repositories.i_credentials_repository import ICredentialsRepository
from app.infrastructure.models import CredentialModel, UserModel


class CredentialsRepository(ICredentialsRepository):
    def __init__(self, session: Session):
        self.session = session

    def store(self, user_id: UUID, password_hash: str) -> None:
        self.session.add(CredentialModel(user_id=user_id, password_hash=password_hash))

    def find(self, username: str) -> tuple[UUID, str] | None:
        statement = (
            select(CredentialModel.user_id, CredentialModel.password_hash)
            .join(UserModel, UserModel.id == CredentialModel.user_id)
            .where(UserModel.username == username)
        )
        row = self.session.execute(statement).one_or_none()
        return (row.user_id, row.password_hash) if row is not None else None

    def exists(self, user_id: UUID) -> bool:
        statement = select(CredentialModel.user_id).where(CredentialModel.user_id == user_id).exists()
        return bool(self.session.scalar(select(statement)))

    def update_hash(self, user_id: UUID, password_hash: str) -> None:
        statement = (
            update(CredentialModel)
            .where(CredentialModel.user_id == user_id)
            .values(password_hash=password_hash)
            .returning(CredentialModel.user_id)
        )
        if self.session.scalar(statement) is None:
            raise EntityNotFound(user_id)

    def delete(self, user_id: UUID) -> bool:
        statement = (
            delete(CredentialModel)
            .where(CredentialModel.user_id == user_id)
            .returning(CredentialModel.user_id)
        )
        return self.session.scalar(statement) is not None
