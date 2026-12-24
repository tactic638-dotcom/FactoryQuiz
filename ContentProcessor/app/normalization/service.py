from datetime import datetime
import hashlib
import json
import logging
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.database import engine
from app.models import ArticleChunk, RawSnapshot, SnapshotProcessing, SourceVersion
from app.normalization.chunking import semantic_chunks
from app.normalization.embeddings import MODEL_DIMENSIONS, MODEL_NAME, embedder


logger = logging.getLogger(__name__)


def normalize_snapshot(snapshot_id: UUID) -> None:
    with Session(engine()) as session:
        work = session.get(SnapshotProcessing, snapshot_id)
        if work is None or work.normalized_at is not None:
            return
        snapshot = session.get(RawSnapshot, snapshot_id)
        payload = snapshot.payload
        source_id = f"habr-career:{snapshot.article_id}"

    document = json.dumps(
        payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False
    )
    fingerprint = hashlib.sha256(document.encode("utf-8")).hexdigest()
    published_at = datetime.fromisoformat(payload["published_at"])
    if published_at.utcoffset() is None:
        raise ValueError("Source publication date must include a timezone")

    model = embedder()
    sections = payload.get("sections") or [{"heading": "", "text": payload["text"]}]
    chunks = [
        (index, section["heading"], chunk)
        for index, section in enumerate(sections)
        for chunk in semantic_chunks(section["text"], model)
    ]
    if not chunks:
        raise ValueError("Snapshot has no text to normalize")
    vectors = model.embed([chunk for _, _, chunk in chunks])

    with Session(engine()) as session, session.begin():
        work = session.get(SnapshotProcessing, snapshot_id, with_for_update=True)
        if work is None or work.normalized_at is not None:
            return

        statement = insert(SourceVersion).values(
            source_id=source_id, version=fingerprint, url=payload["url"],
            title=payload["title"], published_at=published_at,
        ).on_conflict_do_nothing(
            index_elements=[SourceVersion.source_id, SourceVersion.version]
        ).returning(SourceVersion.id)
        version_id = session.scalar(statement)
        if version_id is not None:
            session.add_all(
                ArticleChunk(
                    source_version_id=version_id, position=position, text=text,
                    section_index=section_index, section_heading=heading,
                    embedding_model=MODEL_NAME, embedding=vector,
                )
                for position, ((section_index, heading, text), vector) in enumerate(zip(chunks, vectors, strict=True))
            )
        else:
            version_id = session.execute(
                select(SourceVersion.id).where(
                    SourceVersion.source_id == source_id, SourceVersion.version == fingerprint
                )
            ).scalar_one()
            existing = session.execute(
                select(ArticleChunk.position, ArticleChunk.text, ArticleChunk.embedding_model,
                       func.vector_dims(ArticleChunk.embedding))
                .where(ArticleChunk.source_version_id == version_id)
                .order_by(ArticleChunk.position)
            ).all()
            expected = [(position, text, MODEL_NAME, MODEL_DIMENSIONS)
                        for position, (_, _, text) in enumerate(chunks)]
            if existing != expected:
                raise ValueError("Stored source version has an incompatible chunk layout")

        work.source_version = fingerprint
        work.source_version_id = version_id
        if work.prepared_at is None:
            work.prepared_at = func.now()
        work.normalized_at = func.now()
        if not work.drafts_requested:
            work.next_dispatch_at = None
    logger.info("Snapshot normalized id=%s version_id=%s chunks=%s", snapshot_id, version_id, len(chunks))
