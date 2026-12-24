from app.domain.entities import Quiz
from app.domain.repositories import IQuizRepository
from app.infrastructure.models import QuizModel
from app.infrastructure.repositories.base import SqlAlchemyRepository


class QuizRepository(SqlAlchemyRepository[Quiz, QuizModel], IQuizRepository):
    entity = Quiz
    model = QuizModel
