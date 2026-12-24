from uuid import UUID

from app.application.Cqrs.PollQuestion.Command.CreatePollQuestionCommand import CreatePollQuestionCommand
from app.application.Cqrs.PollQuestion.Command.DeletePollQuestionCommand import DeletePollQuestionCommand
from app.application.Cqrs.PollQuestion.Command.UpdatePollQuestionCommand import UpdatePollQuestionCommand
from app.application.Cqrs.PollQuestion.Query.GetPollQuestion import GetPollQuestion
from app.application.Cqrs.PollQuestion.Query.ListPollQuestions import ListPollQuestions
from app.application.services.transactional_cqrs import TransactionalCqrs
from app.domain.entities import PollQuestion


class PollQuestionCqrsService(TransactionalCqrs):

    def create_poll_question(self, actor_id: UUID, poll_id: UUID, text: str) -> PollQuestion:
        return self.execute(
            actor_id, "poll_question.create",
            lambda tx: CreatePollQuestionCommand(tx).execute_in_transaction(poll_id, text),
        )

    def list_poll_questions(self, actor_id: UUID) -> list[PollQuestion]:
        return self.execute(
            actor_id, "poll_question.read",
            lambda tx: ListPollQuestions(tx).execute_in_transaction(),
        )

    def get_poll_question(self, actor_id: UUID, entity_id: UUID) -> PollQuestion:
        return self.execute(
            actor_id, "poll_question.read",
            lambda tx: GetPollQuestion(tx).execute_in_transaction(entity_id),
        )

    def update_poll_question(self, actor_id: UUID, entity_id: UUID, poll_id: UUID, text: str) -> PollQuestion:
        return self.execute(
            actor_id, "poll_question.update",
            lambda tx: UpdatePollQuestionCommand(tx).execute_in_transaction(entity_id, poll_id, text),
        )

    def delete_poll_question(self, actor_id: UUID, entity_id: UUID) -> None:
        return self.execute(
            actor_id, "poll_question.delete",
            lambda tx: DeletePollQuestionCommand(tx).execute_in_transaction(entity_id),
        )
