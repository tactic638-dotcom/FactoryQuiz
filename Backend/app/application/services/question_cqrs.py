from uuid import UUID

from app.application.Cqrs.Question.Command.CreateQuestionCommand import CreateQuestionCommand
from app.application.Cqrs.Question.Command.DeleteQuestionCommand import DeleteQuestionCommand
from app.application.Cqrs.Question.Command.UpdateQuestionCommand import UpdateQuestionCommand
from app.application.Cqrs.Question.Query.GetQuestion import GetQuestion
from app.application.Cqrs.Question.Query.ListQuestions import ListQuestions
from app.application.services.transactional_cqrs import TransactionalCqrs
from app.domain.entities import Question


class QuestionCqrsService(TransactionalCqrs):

    def create_question(self, actor_id: UUID, quiz_id: UUID, text: str) -> Question:
        return self.execute(
            actor_id, "question.create",
            lambda tx: CreateQuestionCommand(tx).execute_in_transaction(quiz_id, text),
        )

    def list_questions(self, actor_id: UUID) -> list[Question]:
        return self.execute(
            actor_id, "question.read",
            lambda tx: ListQuestions(tx).execute_in_transaction(),
        )

    def get_question(self, actor_id: UUID, entity_id: UUID) -> Question:
        return self.execute(
            actor_id, "question.read",
            lambda tx: GetQuestion(tx).execute_in_transaction(entity_id),
        )

    def update_question(self, actor_id: UUID, entity_id: UUID, quiz_id: UUID, text: str) -> Question:
        return self.execute(
            actor_id, "question.update",
            lambda tx: UpdateQuestionCommand(tx).execute_in_transaction(entity_id, quiz_id, text),
        )

    def delete_question(self, actor_id: UUID, entity_id: UUID) -> None:
        return self.execute(
            actor_id, "question.delete",
            lambda tx: DeleteQuestionCommand(tx).execute_in_transaction(entity_id),
        )
