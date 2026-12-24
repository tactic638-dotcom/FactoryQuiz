from uuid import UUID

from app.application.Cqrs.Poll.Command.CreatePollCommand import CreatePollCommand
from app.application.Cqrs.Poll.Command.DeletePollCommand import DeletePollCommand
from app.application.Cqrs.Poll.Command.UpdatePollCommand import UpdatePollCommand
from app.application.Cqrs.Poll.Query.GetPoll import GetPoll
from app.application.Cqrs.Poll.Query.ListPolls import ListPolls
from app.application.Cqrs.PollQuestion.Query.ListPollQuestionsForPoll import ListPollQuestionsForPoll
from app.application.services.transactional_cqrs import TransactionalCqrs
from app.domain.entities import Poll, PollQuestion


class PollCqrsService(TransactionalCqrs):

    def create_poll(self, actor_id: UUID, title: str) -> Poll:
        return self.execute(
            actor_id, "poll.create",
            lambda tx: CreatePollCommand(tx).execute_in_transaction(title),
        )

    def list_polls(self, actor_id: UUID) -> list[Poll]:
        return self.execute(
            actor_id, "poll.read",
            lambda tx: ListPolls(tx).execute_in_transaction(),
        )

    def get_poll(self, actor_id: UUID, entity_id: UUID) -> Poll:
        return self.execute(
            actor_id, "poll.read",
            lambda tx: GetPoll(tx).execute_in_transaction(entity_id),
        )

    def update_poll(self, actor_id: UUID, entity_id: UUID, title: str) -> Poll:
        return self.execute(
            actor_id, "poll.update",
            lambda tx: UpdatePollCommand(tx).execute_in_transaction(entity_id, title),
        )

    def delete_poll(self, actor_id: UUID, entity_id: UUID) -> None:
        return self.execute(
            actor_id, "poll.delete",
            lambda tx: DeletePollCommand(tx).execute_in_transaction(entity_id),
        )

    def list_poll_questions(self, actor_id: UUID, entity_id: UUID) -> list[PollQuestion]:
        return self.execute(
            actor_id, "poll_question.read",
            lambda tx: ListPollQuestionsForPoll(tx).execute_in_transaction(entity_id),
        )
