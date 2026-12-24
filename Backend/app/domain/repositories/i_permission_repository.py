from abc import abstractmethod

from app.domain.entities import Permission
from .base import IRepository


class IPermissionRepository(IRepository[Permission]):
    @abstractmethod
    def get_by_code(self, code: str) -> Permission | None: ...
