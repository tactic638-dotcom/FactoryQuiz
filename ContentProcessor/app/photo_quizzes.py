import hashlib
from datetime import datetime, timezone
from typing import Annotated
from uuid import NAMESPACE_URL, UUID, uuid5

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.database import DbSession
from app.draft_catalog import CatalogDraft, as_catalog_draft
from app.generation.service import find_draft, lock_source
from app.models import Draft, SourceVersion

router = APIRouter(prefix="/photo-quizzes", tags=["photo quizzes"])
GALLERY = "https://commons.wikimedia.org/wiki/Commons:Featured_pictures/Animals"
PHOTO_PREFIX = "wikimedia-commons:"
COLLECTION_PREFIX = "wikimedia-collection:"


class Selection(BaseModel):
    image_ids: Annotated[list[UUID], Field(min_length=5, max_length=10)]


class AvailablePhoto(BaseModel):
    id: UUID
    file_id: int
    title: str
    caption: str | None
    image: dict


def photo_rows():
    return select(Draft, SourceVersion).join(SourceVersion, Draft.source_version_id == SourceVersion.id).where(
        Draft.kind == "quiz", Draft.status != "rejected", SourceVersion.source_id.startswith(PHOTO_PREFIX)
    )


def image_question(draft: Draft, source: SourceVersion) -> dict | None:
    questions = draft.payload.get("questions", [])
    if len(questions) != 1 or str(source.id) != (questions[0].get("image") or {}).get("id"):
        return None
    return questions[0]


@router.get("/photos", response_model=list[AvailablePhoto])
def list_photos(session: DbSession) -> list[AvailablePhoto]:
    photos = {}
    query = photo_rows().order_by(SourceVersion.published_at.desc(), Draft.created_at.desc(), Draft.id)
    for draft, source in session.execute(query):
        question = image_question(draft, source)
        if question is None:
            continue
        file_id = int(source.source_id.removeprefix(PHOTO_PREFIX))
        photos.setdefault(file_id, AvailablePhoto(
            id=source.id, file_id=file_id, title=source.title, image=question["image"],
            caption=question["image"].get("caption") or question.get("explanation"),
        ))
    return list(photos.values())


@router.post("", response_model=CatalogDraft)
def create_photo_quiz(body: Selection, session: DbSession) -> CatalogDraft:
    lock_photo_assembly(session)
    return save_collection(session, body.image_ids)


def save_collection(session: Session, image_ids: list[UUID], topic: str | None = None) -> CatalogDraft:
    rows = {source.id: (draft, source) for draft, source in session.execute(
        photo_rows().where(SourceVersion.id.in_(image_ids))
    )}
    file_ids = set()
    questions = []
    for identity in image_ids:
        if identity not in rows:
            raise HTTPException(422, "A selected photograph is unavailable")
        draft, source = rows[identity]
        if source.source_id in file_ids:
            raise HTTPException(422, "Choose different Wikimedia files")
        question = image_question(draft, source)
        if question is None:
            raise HTTPException(422, "A selected photograph has no usable question")
        file_ids.add(source.source_id)
        image = {**question["image"], "file_id": int(source.source_id.removeprefix(PHOTO_PREFIX)),
                 "caption": question["image"].get("caption") or question.get("explanation")}
        questions.append({**question, "image": image})

    fingerprint = hashlib.sha256("|".join(sorted(file_ids)).encode()).hexdigest()
    version = hashlib.sha256("|".join(sorted(map(str, image_ids))).encode()).hexdigest()
    source_id = f"{COLLECTION_PREFIX}{fingerprint}"
    identity = uuid5(NAMESPACE_URL, f"{source_id}:{version}")
    title = (f"Фотоквиз: {topic[:120]} · {len(questions)} фото · {fingerprint[:6]}"
             if topic else f"Угадайте животных по фото · {len(questions)} вопросов")
    session.execute(insert(SourceVersion).values(
        id=identity, source_id=source_id, version=version, title=title,
        url=GALLERY, published_at=datetime.now(timezone.utc),
    ).on_conflict_do_nothing())
    source = lock_source(session, identity)
    existing = find_draft(session, source.id, "quiz")
    if existing is not None:
        if existing.status == "rejected":
            raise HTTPException(422, "This selection was rejected")
        return as_catalog_draft(existing, source)
    draft = Draft(
        source_version_id=source.id, kind="quiz", status="draft",
        payload={"title": title, "questions": questions, "photo_collection": True},
    )
    session.add(draft)
    session.flush()
    return as_catalog_draft(draft, source)


def lock_photo_assembly(session: Session) -> None:
    session.execute(select(func.pg_advisory_xact_lock(func.hashtextextended("commons-photo-assembly", 0))))


def assemble_photo_quizzes(session: Session) -> list[UUID]:
    # Serialize independent consumers so they cannot assign the same file to different batches.
    lock_photo_assembly(session)
    identities = {
        str(identity): int(source.removeprefix(PHOTO_PREFIX))
        for identity, source in session.execute(select(SourceVersion.id, SourceVersion.source_id)
                                                .where(SourceVersion.source_id.startswith(PHOTO_PREFIX)))
    }
    used = set()
    collections = select(Draft.payload).join(SourceVersion, Draft.source_version_id == SourceVersion.id).where(
        SourceVersion.source_id.startswith(COLLECTION_PREFIX)
    )
    for payload in session.scalars(collections):
        for question in payload.get("questions", ()):
            image = question.get("image") or {}
            file_id = image.get("file_id") or identities.get(image.get("id"))
            if file_id is not None:
                used.add(file_id)

    batches: dict[str, list[UUID]] = {}
    for photo in list_photos(session):
        if photo.file_id not in used:
            topic = photo.image.get("topic") or "Животные"
            batches.setdefault(topic, []).append(photo.id)

    created = []
    for topic, ids in batches.items():
        while len(ids) >= 5:
            # Avoid leaving a tail of fewer than five when two batches can cover the group.
            count = len(ids) - 5 if 10 < len(ids) < 15 else min(10, len(ids))
            created.append(save_collection(session, ids[:count], topic).id)
            ids = ids[count:]
    return created
