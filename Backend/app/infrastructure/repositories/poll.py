from app.domain.entities import Poll
from app.domain.repositories import IPollRepository
from app.infrastructure.models import PollModel
from app.infrastructure.repositories.base import SqlAlchemyRepository


class PollRepository(SqlAlchemyRepository[Poll, PollModel], IPollRepository):
    entity = Poll
    model = PollModel
