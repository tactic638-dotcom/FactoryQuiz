from uuid import UUID

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from sqlalchemy import case, func, select
from sqlalchemy.exc import IntegrityError

from app.database import DbSession
from app.draft_catalog import router as draft_catalog_router
from app.photo_quizzes import router as photo_quiz_router
from app.photo_quizzes import router as photo_quiz_router
from app.generation.drafts import InsufficientEvidence
from app.generation.service import SourceVersionNotFound, find_draft, get_or_generate, lock_source
from app.models import ArticleChunk, Draft, SourceVersion
from app.schemas import (
    ChunkOutput, DraftInput, DraftOutput, DraftStatusInput, GenerateDraftInput,
    SearchHit, SearchInput, SourceInput, SourceOutput,
)

app = FastAPI(title="FactoryQuiz ContentProcessor")


@app.exception_handler(IntegrityError)
async def integrity_error(request: Request, error: IntegrityError) -> JSONResponse:
    return JSONResponse(status_code=409, content={"detail": "Record conflicts with an existing source or draft"})


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/sources", status_code=201, response_model=SourceOutput)
def add_source(body: SourceInput, session: DbSession) -> SourceVersion:
    source = SourceVersion(
        source_id=body.source_id, version=body.version, url=str(body.url),
        title=body.title, published_at=body.published_at,
    )
    session.add(source)
    session.flush()
    session.add_all(
        ArticleChunk(
            source_version_id=source.id, position=position, text=chunk.text,
            embedding_model=body.embedding_model, embedding=chunk.embedding,
        )
        for position, chunk in enumerate(body.chunks)
    )
    return source


@app.get("/sources/{version_id}", response_model=SourceOutput)
def get_source(version_id: UUID, session: DbSession) -> SourceVersion:
    source = session.get(SourceVersion, version_id)
    if source is None:
        raise HTTPException(404, "Source version not found")
    return source


@app.post("/chunks/search", response_model=list[SearchHit])
def find_chunks(body: SearchInput, session: DbSession) -> list[SearchHit]:
    matching_dimensions = func.vector_dims(ArticleChunk.embedding) == len(body.embedding)
    distance = case(
        (matching_dimensions, ArticleChunk.embedding.l2_distance(body.embedding))
    ).label("distance")
    query = select(
        ArticleChunk.id, ArticleChunk.source_version_id, ArticleChunk.position, ArticleChunk.text, distance,
    ).where(
        ArticleChunk.embedding_model == body.embedding_model,
        matching_dimensions,
    )
    if body.source_version_id is not None:
        query = query.where(ArticleChunk.source_version_id == body.source_version_id)
    query = query.order_by(distance, ArticleChunk.id).limit(body.limit)
    return [SearchHit.model_validate(row) for row in session.execute(query).mappings()]


@app.get("/sources/{version_id}/chunks/{chunk_id}", response_model=ChunkOutput)
def get_chunk(version_id: UUID, chunk_id: UUID, session: DbSession) -> ArticleChunk:
    chunk = session.get(ArticleChunk, chunk_id)
    if chunk is None or chunk.source_version_id != version_id:
        raise HTTPException(404, "Chunk not found for this source version")
    return chunk


@app.post("/drafts/generate", status_code=201, response_model=DraftOutput)
def generate_draft(body: GenerateDraftInput, session: DbSession, response: Response) -> Draft:
    try:
        draft, created = get_or_generate(session, body.source_version_id, body.kind, body.question_count)
    except SourceVersionNotFound:
        raise HTTPException(404, "Source version not found") from None
    except InsufficientEvidence as error:
        raise HTTPException(422, str(error)) from error
    if not created:
        response.status_code = 200
    return draft


@app.post("/drafts", status_code=201, response_model=DraftOutput)
def add_draft(body: DraftInput, session: DbSession) -> Draft:
    try:
        lock_source(session, body.source_version_id)
    except SourceVersionNotFound:
        raise HTTPException(404, "Source version not found") from None
    if find_draft(session, body.source_version_id, body.kind) is not None:
        raise HTTPException(409, "Draft already exists for this source version and kind")
    draft = Draft(**body.model_dump(), status="draft")
    session.add(draft)
    session.flush()
    return draft


@app.get("/drafts/{draft_id}", response_model=DraftOutput)
def get_draft(draft_id: UUID, session: DbSession) -> Draft:
    draft = session.get(Draft, draft_id)
    if draft is None:
        raise HTTPException(404, "Draft not found")
    return draft


@app.patch("/drafts/{draft_id}/status", response_model=DraftOutput)
def change_status(draft_id: UUID, body: DraftStatusInput, session: DbSession) -> Draft:
    draft = get_draft(draft_id, session)
    draft.status = body.status
    return draft


app.include_router(draft_catalog_router)
app.include_router(photo_quiz_router)
app.include_router(photo_quiz_router)
