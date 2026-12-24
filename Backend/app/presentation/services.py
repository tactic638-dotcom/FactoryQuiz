from typing import Annotated

from fastapi import Depends, Request

from app.application.services.assessment import AssessmentService
from app.application.services.registration import RegistrationService
from app.application.services.quiz_cqrs import QuizCqrsService
from app.application.services.question_cqrs import QuestionCqrsService
from app.application.services.poll_cqrs import PollCqrsService
from app.application.services.poll_question_cqrs import PollQuestionCqrsService
from app.application.services.permission_cqrs import PermissionCqrsService
from app.application.services.role_cqrs import RoleCqrsService
from app.application.services.user_cqrs import UserCqrsService
from app.infrastructure.db_context import DbContext
from app.infrastructure.security import passwords


def get_registration_service(request: Request) -> RegistrationService:
    db: DbContext = request.app.state.db
    return RegistrationService(db.unit_of_work(), passwords.hash)


def get_assessment_service(request: Request) -> AssessmentService:
    db: DbContext = request.app.state.db
    return AssessmentService(db.unit_of_work())


Registration = Annotated[RegistrationService, Depends(get_registration_service)]
Assessment = Annotated[AssessmentService, Depends(get_assessment_service)]


def get_quiz_operations(request: Request) -> QuizCqrsService:
    db: DbContext = request.app.state.db
    return QuizCqrsService(db.unit_of_work())


QuizOperations = Annotated[QuizCqrsService, Depends(get_quiz_operations)]


def get_question_operations(request: Request) -> QuestionCqrsService:
    db: DbContext = request.app.state.db
    return QuestionCqrsService(db.unit_of_work())


QuestionOperations = Annotated[QuestionCqrsService, Depends(get_question_operations)]


def get_poll_operations(request: Request) -> PollCqrsService:
    db: DbContext = request.app.state.db
    return PollCqrsService(db.unit_of_work())


PollOperations = Annotated[PollCqrsService, Depends(get_poll_operations)]


def get_poll_question_operations(request: Request) -> PollQuestionCqrsService:
    db: DbContext = request.app.state.db
    return PollQuestionCqrsService(db.unit_of_work())


PollQuestionOperations = Annotated[PollQuestionCqrsService, Depends(get_poll_question_operations)]


def get_permission_operations(request: Request) -> PermissionCqrsService:
    db: DbContext = request.app.state.db
    return PermissionCqrsService(db.unit_of_work())


PermissionOperations = Annotated[PermissionCqrsService, Depends(get_permission_operations)]


def get_role_operations(request: Request) -> RoleCqrsService:
    db: DbContext = request.app.state.db
    return RoleCqrsService(db.unit_of_work())


RoleOperations = Annotated[RoleCqrsService, Depends(get_role_operations)]


def get_user_operations(request: Request) -> UserCqrsService:
    db: DbContext = request.app.state.db
    return UserCqrsService(db.unit_of_work())


UserOperations = Annotated[UserCqrsService, Depends(get_user_operations)]
