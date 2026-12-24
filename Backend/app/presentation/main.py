import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.application.services.assessment import AttemptUserNotFound
from app.application.services.transactional_cqrs import CqrsAccessDenied, CqrsActorNotFound
from app.domain.errors import EntityConflict, EntityNotFound, InvalidEntity
from app.infrastructure.db_context import DbContext
from app.infrastructure.security import AccessTokens
from app.presentation.security import unauthorized
from app.presentation.routes import auth, assessment_attempt, assessment_authoring, drafts, permission, poll, poll_question, question, quiz, role, user
from app.presentation.routes.media import router as media_router
from app.presentation.routes.adaptation import router as adaptation_router


def create_app(db: DbContext | None = None, jwt_secret: str | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.tokens = AccessTokens(jwt_secret if jwt_secret is not None else os.environ["JWT_SECRET"])
        context = db if db is not None else DbContext.from_env()
        app.state.db = context
        try:
            yield
        finally:
            if db is None:
                context.close()

    app = FastAPI(title="FactoryQuiz Backend", lifespan=lifespan)

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, error: RequestValidationError) -> JSONResponse:
        details = [
            {key: issue[key] for key in ("loc", "msg", "type")}
            for issue in error.errors()
        ]
        return JSONResponse(status_code=422, content={"detail": details})

    @app.exception_handler(CqrsActorNotFound)
    @app.exception_handler(AttemptUserNotFound)
    async def attempt_user_not_found(request: Request, error: AttemptUserNotFound | CqrsActorNotFound) -> JSONResponse:
        failure = unauthorized()
        return JSONResponse(
            status_code=failure.status_code,
            content={"detail": failure.detail},
            headers=failure.headers,
        )

    @app.exception_handler(CqrsAccessDenied)
    async def cqrs_access_denied(request: Request, error: CqrsAccessDenied) -> JSONResponse:
        return JSONResponse(status_code=403, content={"detail": "Insufficient permissions"})

    @app.exception_handler(EntityNotFound)
    async def entity_not_found(request: Request, error: EntityNotFound) -> JSONResponse:
        return JSONResponse(status_code=status.HTTP_404_NOT_FOUND, content={"detail": str(error)})

    @app.exception_handler(EntityConflict)
    async def entity_conflict(request: Request, error: EntityConflict) -> JSONResponse:
        return JSONResponse(status_code=status.HTTP_409_CONFLICT, content={"detail": str(error)})

    @app.exception_handler(InvalidEntity)
    async def invalid_entity(request: Request, error: InvalidEntity) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, content={"detail": str(error)}
        )

    for resource in (auth, assessment_attempt, assessment_authoring, drafts, quiz, question, poll, poll_question, user, role, permission):
        app.include_router(resource.router)
    app.include_router(media_router)
    app.include_router(adaptation_router)

    return app


app = create_app()
