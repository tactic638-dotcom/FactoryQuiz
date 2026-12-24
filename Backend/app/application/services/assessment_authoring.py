from dataclasses import dataclass
from typing import Literal
from uuid import UUID

from app.application.Cqrs.Poll.Command.CreatePollCommand import CreatePollCommand
from app.application.Cqrs.PollQuestion.Command.CreatePollQuestionCommand import CreatePollQuestionCommand
from app.application.Cqrs.Question.Command.CreateQuestionCommand import CreateQuestionCommand
from app.application.Cqrs.Quiz.Command.CreateQuizCommand import CreateQuizCommand
from app.application.ports.unit_of_work import IUnitOfWork
from app.application.services.access import has_admin_role
from app.application.services.assessment_snapshot import versioned_snapshot
from app.domain.entities import Poll, Quiz
from app.domain.errors import InvalidEntity


class AuthoringUserNotFound(LookupError):
    pass


class AuthoringForbidden(PermissionError):
    pass


@dataclass(slots=True)
class AssessmentAuthoringService:
    work: IUnitOfWork

    def create(
        self, kind: Literal["quiz", "poll"], title: str, questions: list[str], *, actor_id: UUID
    ) -> Quiz | Poll:
        with self.work.transaction() as tx:
            actor = tx.users.get(actor_id)
            if actor is None:
                raise AuthoringUserNotFound
            if not has_admin_role(tx.roles.get_many(actor.role_ids)):
                raise AuthoringForbidden
            if not 1 <= len(questions) <= 30:
                raise InvalidEntity("Provide 1 to 30 questions")
            if kind == "quiz":
                quiz = CreateQuizCommand(tx).execute_in_transaction(title)
                command = CreateQuestionCommand(tx)
                for text in questions:
                    command.execute_in_transaction(quiz.id, text)
                versioned_snapshot(tx, quiz.id, None)
                return quiz

            poll = CreatePollCommand(tx).execute_in_transaction(title)
            poll_command = CreatePollQuestionCommand(tx)
            for text in questions:
                poll_command.execute_in_transaction(poll.id, text)
            versioned_snapshot(tx, None, poll.id)
            return poll
