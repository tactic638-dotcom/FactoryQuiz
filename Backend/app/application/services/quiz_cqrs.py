from uuid import UUID

from app.application.Cqrs.Quiz.Command.CreateQuizCommand import CreateQuizCommand
from app.application.Cqrs.Quiz.Command.DeleteQuizCommand import DeleteQuizCommand
from app.application.Cqrs.Quiz.Command.UpdateQuizCommand import UpdateQuizCommand
from app.application.Cqrs.Quiz.Query.GetQuiz import GetQuiz
from app.application.Cqrs.Quiz.Query.ListQuizzes import ListQuizzes
from app.application.Cqrs.Question.Query.ListQuestionsForQuiz import ListQuestionsForQuiz
from app.application.services.transactional_cqrs import TransactionalCqrs
from app.domain.entities import Quiz, Question


class QuizCqrsService(TransactionalCqrs):

    def create_quiz(self, actor_id: UUID, title: str) -> Quiz:
        return self.execute(
            actor_id, "quiz.create",
            lambda tx: CreateQuizCommand(tx).execute_in_transaction(title),
        )

    def list_quizzes(self, actor_id: UUID) -> list[Quiz]:
        return self.execute(
            actor_id, "quiz.read",
            lambda tx: ListQuizzes(tx).execute_in_transaction(),
        )

    def get_quiz(self, actor_id: UUID, entity_id: UUID) -> Quiz:
        return self.execute(
            actor_id, "quiz.read",
            lambda tx: GetQuiz(tx).execute_in_transaction(entity_id),
        )

    def update_quiz(self, actor_id: UUID, entity_id: UUID, title: str) -> Quiz:
        return self.execute(
            actor_id, "quiz.update",
            lambda tx: UpdateQuizCommand(tx).execute_in_transaction(entity_id, title),
        )

    def delete_quiz(self, actor_id: UUID, entity_id: UUID) -> None:
        return self.execute(
            actor_id, "quiz.delete",
            lambda tx: DeleteQuizCommand(tx).execute_in_transaction(entity_id),
        )

    def list_quiz_questions(self, actor_id: UUID, entity_id: UUID) -> list[Question]:
        return self.execute(
            actor_id, "question.read",
            lambda tx: ListQuestionsForQuiz(tx).execute_in_transaction(entity_id),
        )
