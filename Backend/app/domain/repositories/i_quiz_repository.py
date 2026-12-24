from app.domain.entities import Quiz
from .base import IRepository


class IQuizRepository(IRepository[Quiz]):
    pass
