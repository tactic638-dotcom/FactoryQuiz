from collections.abc import Iterator
from contextlib import contextmanager
from sqlalchemy import text

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.application.ports.unit_of_work import IUnitOfWork
from app.domain.errors import EntityConflict
from app.infrastructure.repositories.quiz import QuizRepository
from app.infrastructure.repositories.question import QuestionRepository
from app.infrastructure.repositories.poll import PollRepository
from app.infrastructure.repositories.poll_question import PollQuestionRepository
from app.infrastructure.repositories.user import UserRepository
from app.infrastructure.repositories.role import RoleRepository
from app.infrastructure.repositories.permission import PermissionRepository
from app.infrastructure.repositories.assessment_attempt import AssessmentAttemptRepository
from app.infrastructure.repositories.assessment_result import AssessmentResultRepository
from app.infrastructure.repositories.assessment_version import AssessmentVersionRepository
from app.infrastructure.repositories.adaptation import AdaptationRepository
from app.infrastructure.repositories.credentials import CredentialsRepository
from app.infrastructure.repositories.draft_publication import DraftPublicationRepository


def _integrity_conflict(error: IntegrityError) -> EntityConflict | None:
    match getattr(error.orig, "sqlstate", None):
        case "23505":
            return EntityConflict("A record with the same unique key already exists")
        case "23503":
            return EntityConflict("Operation violates a reference to another record")
    return None


class UnitOfWork(IUnitOfWork):
    def lock_registration_roles(self) -> None:
        self.session.execute(text("SELECT pg_advisory_xact_lock(hashtextextended('factoryquiz:registration-roles', 0))"))

    def __init__(self, sessions: sessionmaker[Session]):
        self._sessions = sessions
        self._session: Session | None = None

    @property
    def session(self) -> Session:
        if self._session is None:
            raise RuntimeError("No active UnitOfWork transaction")
        return self._session

    def begin_transaction(self) -> None:
        if self._session is not None:
            raise RuntimeError("UnitOfWork already has an active transaction")
        session = self._sessions()
        try:
            session.begin()
        except BaseException:
            session.close()
            raise
        self._session = session

    def _close(self) -> None:
        session = self._session
        self._session = None
        if session is not None:
            session.close()

    def commit(self) -> None:
        try:
            self.session.commit()
        except IntegrityError as error:
            conflict = _integrity_conflict(error)
            if conflict is not None:
                raise conflict from error
            raise
        finally:
            self._close()

    def rollback(self) -> None:
        try:
            if self._session is not None:
                self._session.rollback()
        finally:
            self._close()

    @contextmanager
    def transaction(self) -> Iterator[IUnitOfWork]:
        self.begin_transaction()
        try:
            yield self
            self.commit()
        except IntegrityError as error:
            self.rollback()
            conflict = _integrity_conflict(error)
            if conflict is not None:
                raise conflict from error
            raise
        except BaseException:
            self.rollback()
            raise

    @property
    def quizzes(self) -> QuizRepository:
        return QuizRepository(self.session)

    @property
    def questions(self) -> QuestionRepository:
        return QuestionRepository(self.session)

    @property
    def polls(self) -> PollRepository:
        return PollRepository(self.session)

    @property
    def poll_questions(self) -> PollQuestionRepository:
        return PollQuestionRepository(self.session)

    @property
    def users(self) -> UserRepository:
        return UserRepository(self.session)

    @property
    def roles(self) -> RoleRepository:
        return RoleRepository(self.session)

    @property
    def permissions(self) -> PermissionRepository:
        return PermissionRepository(self.session)

    @property
    def attempts(self) -> AssessmentAttemptRepository:
        return AssessmentAttemptRepository(self.session)

    @property
    def assessment_results(self) -> AssessmentResultRepository:
        return AssessmentResultRepository(self.session)

    @property
    def assessment_versions(self) -> AssessmentVersionRepository:
        return AssessmentVersionRepository(self.session)

    @property
    def adaptation(self) -> AdaptationRepository:
        return AdaptationRepository(self.session)

    @property
    def credentials(self) -> CredentialsRepository:
        return CredentialsRepository(self.session)

    @property
    def draft_publications(self) -> DraftPublicationRepository:
        return DraftPublicationRepository(self.session)
