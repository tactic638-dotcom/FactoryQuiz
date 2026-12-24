import hashlib
import json
import time
from urllib.parse import urlsplit
from uuid import NAMESPACE_URL, uuid5

import httpx

from app.http import UnsupportedPage, download
from app.parsing.commons import (
    COMMONS_API, GALLERY_URL, RASTER_TYPES, GalleryPhoto, gallery_photos, https_host, metadata_text,
)
from app.services.commons_storage import image_exists, save_image

MAX_IMAGE_BYTES = 5 * 1024 * 1024
HEADERS = {"User-Agent": "FactoryQuiz/1.0 (educational image quiz; https://github.com/tactic638-dotcom/FactoryQuiz)"}
MEDIA_HOSTS = {"upload.wikimedia.org", "thumb.wikimedia.org"}


def discover() -> list[GalleryPhoto]:
    return gallery_photos(download(GALLERY_URL))


def import_photo(file: str, species: str, caption: str, alternatives: list[str], topic: str | None = None) -> None:
    response = httpx.get(COMMONS_API, headers=HEADERS, timeout=15, params={
        "action": "query", "format": "json", "formatversion": 2, "titles": file,
        "prop": "imageinfo", "iilimit": 1, "iiurlwidth": 640, "iiprop": "timestamp|sha1|url|mime|extmetadata",
        "iiextmetadatafilter": "Artist|LicenseShortName|LicenseUrl|ImageDescription|Restrictions",
    })
    response.raise_for_status()
    payload = response.json()
    if "error" in payload:
        raise ValueError(f"Wikimedia API error: {payload['error'].get('code')}")
    page = payload["query"]["pages"][0]
    if page.get("missing") or not page.get("imageinfo"):
        raise UnsupportedPage("File metadata unavailable")
    info = page["imageinfo"][0]
    meta = info["extmetadata"]
    license_name = metadata_text(meta, "LicenseShortName")
    license_url = metadata_text(meta, "LicenseUrl")
    author = metadata_text(meta, "Artist")
    license_path = urlsplit(license_url).path
    if (
        not author or not license_name or metadata_text(meta, "Restrictions")
        or not https_host(license_url, {"creativecommons.org"})
        or not license_path.startswith(("/licenses/by/", "/licenses/by-sa/", "/publicdomain/zero/"))
    ):
        raise UnsupportedPage("File has no supported Creative Commons license or attribution")

    photo_url = info.get("thumburl", "")
    source_url = info.get("descriptionurl", "")
    if (
        info.get("mime") not in RASTER_TYPES
        or not https_host(photo_url, MEDIA_HOSTS)
        or not https_host(source_url, {"commons.wikimedia.org"})
        or not urlsplit(source_url).path.startswith("/wiki/File:")
    ):
        raise UnsupportedPage("File has no supported raster thumbnail")

    item = {
        "file_id": page["pageid"], "sha1": info["sha1"], "date": info["timestamp"],
        "source_url": source_url, "name": species, "caption": caption,
        "description": metadata_text(meta, "ImageDescription")[:4000],
        "author": author[:500], "license": license_name, "license_url": license_url,
        "alternatives": alternatives,
        **({"topic": topic} if topic else {}),
    }
    version = hashlib.sha256(json.dumps(item, sort_keys=True).encode()).hexdigest()
    image_id = uuid5(NAMESPACE_URL, f"wikimedia-commons:{page['pageid']}:{version}")
    if image_exists(image_id):
        return
    deadline = time.monotonic() + 40
    with httpx.stream("GET", photo_url, headers=HEADERS, timeout=15) as photo:
        photo.raise_for_status()
        mime = photo.headers.get("Content-Type", "").split(";", 1)[0].strip().lower()
        if mime not in RASTER_TYPES:
            raise UnsupportedPage("Unsupported thumbnail content type")
        body = bytearray()
        for chunk in photo.iter_bytes(chunk_size=65536):
            if time.monotonic() > deadline:
                raise ValueError("Thumbnail download deadline exceeded")
            if len(body) + len(chunk) > MAX_IMAGE_BYTES:
                raise UnsupportedPage("Thumbnail exceeds size limit")
            body.extend(chunk)
        if not body:
            raise ValueError("Empty thumbnail")
    item.update(id=str(image_id), version=version)
    save_image(image_id, item, bytes(body), mime)
