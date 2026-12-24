from abc import abstractmethod

from app.domain.entities import Role
from .base import IRepository


class IRoleRepository(IRepository[Role]):
    @abstractmethod
    def get_by_name(self, name: str) -> Role | None: ...
