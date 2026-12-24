from abc import ABC, abstractmethod
from contextlib import AbstractContextManager

from app.domain.repositories.i_quiz_repository import IQuizRepository
from app.domain.repositories.i_question_repository import IQuestionRepository
from app.domain.repositories.i_poll_repository import IPollRepository
from app.domain.repositories.i_poll_question_repository import IPollQuestionRepository
from app.domain.repositories.i_user_repository import IUserRepository
from app.domain.repositories.i_role_repository import IRoleRepository
from app.domain.repositories.i_permission_repository import IPermissionRepository
from app.domain.repositories.i_assessment_attempt_repository import IAssessmentAttemptRepository
from app.domain.repositories.i_assessment_result_repository import IAssessmentResultRepository
from app.domain.repositories.i_assessment_version_repository import IAssessmentVersionRepository
from app.domain.repositories.i_adaptation_repository import IAdaptationRepository
from app.domain.repositories.i_credentials_repository import ICredentialsRepository
from app.domain.repositories.i_draft_publication_repository import IDraftPublicationRepository


class IUnitOfWork(ABC):
    @abstractmethod
    def lock_registration_roles(self) -> None: ...

    @abstractmethod
    def begin_transaction(self) -> None:
        """Begin a transaction. Nested transactions are rejected."""

    @abstractmethod
    def commit(self) -> None:
        """Commit the active transaction and release its resources."""

    @abstractmethod
    def rollback(self) -> None:
        """Roll back an active transaction and release its resources."""

    @abstractmethod
    def transaction(self) -> AbstractContextManager["IUnitOfWork"]:
        """Commit on successful exit and roll back on exception."""

    @property
    @abstractmethod
    def quizzes(self) -> IQuizRepository: ...

    @property
    @abstractmethod
    def questions(self) -> IQuestionRepository: ...

    @property
    @abstractmethod
    def polls(self) -> IPollRepository: ...

    @property
    @abstractmethod
    def poll_questions(self) -> IPollQuestionRepository: ...

    @property
    @abstractmethod
    def users(self) -> IUserRepository: ...

    @property
    @abstractmethod
    def roles(self) -> IRoleRepository: ...

    @property
    @abstractmethod
    def permissions(self) -> IPermissionRepository: ...

    @property
    @abstractmethod
    def attempts(self) -> IAssessmentAttemptRepository: ...

    @property
    @abstractmethod
    def assessment_results(self) -> IAssessmentResultRepository: ...

    @property
    @abstractmethod
    def assessment_versions(self) -> IAssessmentVersionRepository: ...

    @property
    @abstractmethod
    def adaptation(self) -> IAdaptationRepository: ...

    @property
    @abstractmethod
    def credentials(self) -> ICredentialsRepository: ...

    @property
    @abstractmethod
    def draft_publications(self) -> IDraftPublicationRepository: ...
