from app.domain.entities import Poll
from .base import IRepository


class IPollRepository(IRepository[Poll]):
    pass
