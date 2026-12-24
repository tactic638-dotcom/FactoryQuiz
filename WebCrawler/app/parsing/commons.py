import re
from dataclasses import dataclass
from html import unescape
from urllib.parse import unquote, urlsplit

from bs4 import BeautifulSoup

GALLERY_URL = "https://commons.wikimedia.org/wiki/Commons:Featured_pictures/Animals"
COMMONS_API = "https://commons.wikimedia.org/w/api.php"
TAXON = re.compile(r"[A-Z][a-z]+ [a-z][a-z-]+")
RASTER_TYPES = {"image/jpeg", "image/png", "image/webp"}


@dataclass(frozen=True)
class GalleryPhoto:
    file: str
    species: str
    caption: str
    topic: str = "Животные"


def gallery_photos(html: str) -> list[GalleryPhoto]:
    photos = {}
    files = set()
    topic = "Животные"
    for box in BeautifulSoup(html, "html.parser").select("h1, h2, .gallerybox"):
        if box.name in {"h1", "h2"}:
            heading = box.select_one(".mw-headline") or box
            text = heading.get_text(" ", strip=True)
            if text:
                topic = text[:120]
            continue
        link = box.select_one('.thumb a[href^="/wiki/File:"]')
        caption = box.select_one(".gallerytext")
        if link is None or caption is None:
            continue
        label = caption.select_one('i a[href^="/wiki/"]')
        if label is None or not TAXON.fullmatch(species := label.get_text(" ", strip=True)):
            continue
        article = unquote(label["href"].removeprefix("/wiki/")).replace("_", " ")
        if article.removeprefix("Category:") != species:
            continue
        subtitle = caption.get_text(" ", strip=True)
        if not subtitle.startswith(species) or len(caption.select("i")) != 1:
            continue
        file = unquote(urlsplit(link["href"]).path.removeprefix("/wiki/")).replace("_", " ")
        if not file.lower().endswith((".jpg", ".jpeg", ".png", ".webp")) or file in files:
            continue
        files.add(file)
        photos.setdefault(species, GalleryPhoto(file, species, subtitle, topic))
    return list(photos.values())


def https_host(url: str, hosts: set[str]) -> bool:
    target = urlsplit(url)
    return target.scheme == "https" and target.netloc in hosts


def metadata_text(metadata: dict, key: str) -> str:
    value = metadata.get(key, {}).get("value", "")
    if "<" in value:
        return BeautifulSoup(value, "html.parser").get_text(" ", strip=True)
    return unescape(value).strip()
