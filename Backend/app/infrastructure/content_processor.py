import logging
from uuid import UUID

import httpx
from pydantic import ValidationError

from app.application.services.draft_schemas import RemoteDraft


logger = logging.getLogger(__name__)


class ContentProcessorUnavailable(RuntimeError):
    pass


class RemoteDraftNotFound(LookupError):
    pass


class InvalidPhotoSelection(ValueError):
    pass


class ContentProcessorClient:
    def __init__(self, base_url: str):
        self.base_url = base_url.rstrip("/")

    def get(self, draft_id: UUID) -> RemoteDraft:
        return RemoteDraft.model_validate(self._request(f"/draft-catalog/{draft_id}"))

    def photos(self) -> list[dict]:
        return self._request("/photo-quizzes/photos")

    def create_photo_quiz(self, image_ids: list[UUID]) -> RemoteDraft:
        try:
            response = httpx.post(f"{self.base_url}/photo-quizzes",
                                  json={"image_ids": [str(identity) for identity in image_ids]}, timeout=12)
            if response.status_code == 422:
                raise InvalidPhotoSelection("Выберите от 5 до 10 разных доступных фотографий Wikimedia.")
            response.raise_for_status()
            return RemoteDraft.model_validate(response.json())
        except httpx.HTTPError as error:
            raise ContentProcessorUnavailable from error

    def list(self, *, popular_polls: bool = False) -> list[RemoteDraft]:
        payload = self._request("/draft-catalog", {"kind": "poll", "popular": "true", "limit": 100}
                                if popular_polls else {"limit": 100})
        # Older manually stored draft JSON may not have the multiple-choice schema.
        if not isinstance(payload, list):
            raise ContentProcessorUnavailable
        drafts = []
        for candidate in payload:
            try:
                drafts.append(RemoteDraft.model_validate(candidate))
            except ValidationError:
                identity = candidate.get("id") if isinstance(candidate, dict) else None
                logger.warning("Skipping invalid ContentProcessor draft id=%s", identity)
        return drafts

    def _request(self, path: str, params: dict | None = None):
        try:
            response = httpx.get(f"{self.base_url}{path}", params=params, timeout=12)
            if response.status_code == 404:
                raise RemoteDraftNotFound
            response.raise_for_status()
            return response.json()
        except (httpx.HTTPError, ValueError) as error:
            raise ContentProcessorUnavailable from error
