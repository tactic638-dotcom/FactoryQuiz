from abc import abstractmethod

from app.domain.entities import User
from .base import IRepository


class IUserRepository(IRepository[User]):
    @abstractmethod
    def get_by_username(self, username: str) -> User | None: ...
