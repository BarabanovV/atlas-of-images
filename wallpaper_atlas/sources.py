from dataclasses import dataclass
from html.parser import HTMLParser
import json
import ssl
import sys
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

from . import REPOSITORY_URL, __version__


@dataclass(frozen=True)
class ImageRecord:
    source: str
    source_id: str
    title: str
    creator: str | None
    date: str | None
    description: str | None
    page_url: str
    image_url: str
    rights: str | None
    sha256: str | None = None


class PlainText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []

    def handle_data(self, data: str):
        self.parts.append(data)

    def handle_starttag(self, tag: str, attrs):
        if tag in {"p", "br", "li", "div"}:
            self.parts.append(" ")


def plain_text(value: str | None) -> str | None:
    if not value:
        return None
    parser = PlainText()
    parser.feed(value)
    parser.close()
    return " ".join("".join(parser.parts).split()) or None


def https_url(value: str | None) -> bool:
    if not value:
        return False
    parsed = urlsplit(value)
    return parsed.scheme == "https" and bool(parsed.hostname) and parsed.username is None


def open_url(url: str, accept: str, *, timeout: float = 15):
    if not https_url(url):
        raise ValueError(f"Expected an HTTPS URL: {url}")
    request = Request(url, headers={
        "Accept": accept,
        "User-Agent": f"AtlasOfImages/{__version__} ({REPOSITORY_URL})",
    })
    if sys.platform == "win32":
        from truststore import SSLContext

        response = urlopen(request, timeout=timeout, context=SSLContext(ssl.PROTOCOL_TLS_CLIENT))
    else:
        response = urlopen(request, timeout=timeout)
    if not https_url(response.geturl()):
        response.close()
        raise ValueError("Source redirected outside HTTPS")
    return response


def fetch_json(url: str, params: dict, *, timeout: float = 15):
    with open_url(f"{url}?{urlencode(params)}", "application/json", timeout=timeout) as response:
        limit = 4 * 1024 * 1024
        data = response.read(limit + 1)
        if len(data) > limit:
            raise ValueError("Source response exceeds the metadata size limit")
        return json.loads(data)


def museum_images(query: str, limit: int, *, skip: int = 0) -> list[ImageRecord]:
    records, _, _ = museum_page(query, limit, skip)
    return records


def museum_page(query: str, limit: int, skip: int, *, timeout: float = 15) -> tuple[list[ImageRecord], int, bool]:
    data = fetch_json("https://openaccess-api.clevelandart.org/api/artworks/", {
        "q": query,
        "type": "Painting",
        "cc0": 1,
        "has_image": 1,
        "limit": limit,
        "skip": skip,
    }, timeout=timeout)
    records = []
    for row in data["data"]:
        sizes = row.get("images") or {}
        image = (sizes.get("print") or sizes.get("web") or {}).get("url")
        if row.get("share_license_status") != "CC0" or not https_url(image) or not https_url(row.get("url")):
            continue
        creators = "; ".join(creator["description"] for creator in row.get("creators", [])
                             if creator.get("description"))
        records.append(ImageRecord(
            "cma", str(row["id"]), plain_text(row.get("title")) or "Untitled",
            plain_text(creators), plain_text(row.get("creation_date")),
            plain_text(row.get("wall_description") or row.get("tombstone")
                       or row.get("digital_description")),
            row["url"], image, "CC0 — Cleveland Museum of Art Open Access.",
        ))
    next_offset = skip + len(data["data"])
    return records, next_offset, next_offset >= int(data["info"]["total"]) or not data["data"]


def space_images(limit: int) -> list[ImageRecord]:
    records, _ = space_page(limit, 1)
    return records


def space_page(limit: int, page: int, *, timeout: float = 15) -> tuple[list[ImageRecord], bool]:
    data = fetch_json("https://science.nasa.gov/wp-json/wp/v2/apod-basic", {
        "per_page": limit,
        "page": page,
    }, timeout=timeout)
    records = []
    for row in data:
        image = row.get("hdurl") or row.get("url")
        page = row.get("permalink")
        if row.get("media_type") != "image" or not https_url(image) or not https_url(page):
            continue
        credit = plain_text(row.get("credit"))
        rights = plain_text(row.get("copyright"))
        records.append(ImageRecord(
            "apod", str(row["post_id"]), plain_text(row.get("title")) or "Untitled",
            credit, row.get("date"), plain_text(row.get("explanation")), page, image,
            f"APOD copyright field: {rights}. Check the source for usage terms." if rights
            else None,
        ))
    return records, len(data) < limit
