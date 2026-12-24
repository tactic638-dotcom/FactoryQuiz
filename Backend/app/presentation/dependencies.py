from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.infrastructure.db_context import DbContext


def get_session(request: Request) -> Iterator[Session]:
    context: DbContext = request.app.state.db
    with context.transaction() as session:
        yield session


DbSession = Annotated[Session, Depends(get_session, scope="function")]
