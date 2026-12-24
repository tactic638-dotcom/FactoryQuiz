import json
from typing import Any

from botocore.client import BaseClient

MAX_JSON_BYTES = 16 * 1024 * 1024


class SnapshotStorage:
    def __init__(self, client: BaseClient, bucket: str):
        self.client = client
        self.bucket = bucket

    def read(self, article_id: int, object_key: str) -> dict[str, Any]:
        if object_key != f"habr-career/articles/{article_id}.json":
            raise ValueError("Unexpected article key")
        response = self.client.get_object(Bucket=self.bucket, Key=object_key)
        with response["Body"] as stream:
            raw = stream.read(MAX_JSON_BYTES + 1)
        if len(raw) > MAX_JSON_BYTES:
            raise ValueError("Snapshot exceeds size limit")
        payload = json.loads(raw)
        if (
            not isinstance(payload, dict)
            or type(payload.get("id")) is not int
            or payload["id"] != article_id
            or any(not isinstance(payload.get(field), str) or not payload[field].strip()
                   for field in ("url", "title", "published_at", "text"))
        ):
            raise ValueError("Malformed article snapshot")
        sections = payload.get("sections")
        if sections is not None and (
            not isinstance(sections, list)
            or any(not isinstance(section, dict) or not isinstance(section.get("heading"), str)
                   or not isinstance(section.get("text"), str) or not section["text"].strip()
                   for section in sections)
        ):
            raise ValueError("Malformed article sections")
        return payload
