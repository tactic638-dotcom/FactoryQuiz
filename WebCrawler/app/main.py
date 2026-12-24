from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.article_routes import router
from app.commons_routes import router as commons_router
from app.tasks import enqueue_journals


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    enqueue_journals()
    yield


app = FastAPI(title="FactoryQuiz WebCrawler", lifespan=lifespan)
app.include_router(router)
app.include_router(commons_router)
