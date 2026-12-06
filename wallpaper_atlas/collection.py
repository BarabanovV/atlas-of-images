"""Reviewed selections. Legacy provider preferences remain independent."""
from dataclasses import dataclass
from datetime import date
from hashlib import sha256
import json
import logging
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit

from .sources import ImageRecord, https_url


BUNDLED = Path(__file__).with_name("assets") / "collection.json"
LEGACY = "legacy"
NASA_TERMS = "https://www.nasa.gov/nasa-brand-center/images-and-media/"


def eligible(row):
    image = row["image"]
    rights = image["rights"]
    if not all(https_url(url) for url in (image["url"], row["record_url"],
                                         rights.get("terms_url"), rights.get("evidence_url"))):
        return False
    if not rights.get("checked_on"):
        return False
    date.fromisoformat(rights["checked_on"])
    host = urlsplit(image["url"]).hostname
    if row["source"] == "cma":
        return (row["domain"] == "painting" and rights["status"] == "CC0-1.0"
                and host == "openaccess-cdn.clevelandart.org"
                and rights.get("evidence_field") == "share_license_status")
    return (row["source"] == "nasa" and row["domain"] == "space" and "genre" not in row
            and host == "assets.science.nasa.gov" and rights["status"] == "other"
            and rights["terms_url"] == NASA_TERMS and rights["evidence_url"] == row["record_url"]
            and urlsplit(row["record_url"]).hostname == "science.nasa.gov"
            and rights.get("evidence_field") == "Credit" and bool(row.get("credit_line")))


def localized(field, language):
    if not field:
        return None
    original = field["original"]["text"]
    translation = field.get("translations", {}).get(language)
    if translation and translation.get("translation_source_hash") in (
            None, sha256(original.encode()).hexdigest()):
        return translation["text"]
    return original


def as_image(row, language):
    rights = row["image"]["rights"]
    credit = " · ".join(filter(None, (row.get("holding_institution"), row.get("credit_line"))))
    terms = "CC0 1.0" if rights["status"] == "CC0-1.0" else "NASA Media Guidelines"
    return ImageRecord(row["source"], row["record_id"], localized(row["title"], language),
                       ", ".join(row.get("creators", [])), row.get("creation_date"),
                       localized(row.get("description"), language), row["record_url"],
                       row["image"]["url"], f"{credit}\n{terms} · {rights['terms_url']}")


def space_topics(row):
    if row["domain"] != "space":
        return set()
    return {tag["id"] for tag in row.get("themes", []) if tag["id"].startswith("space-")}


def matches(row, key):
    return key in ("all", row["domain"], row.get("genre", {}).get("id")) or key in space_topics(row)


def validate(data):
    if data["rules_version"] != 1 or not data["data_version"]:
        raise ValueError("Unsupported selection rules or missing data version")
    seen = set()
    genres = set()
    domains = set()
    topics = set()
    for row in data["records"]:
        identity = row["source"], row["record_id"]
        if identity in seen or row["schema_version"] != 1 or not eligible(row):
            raise ValueError(f"Duplicate or ineligible record: {identity}")
        seen.add(identity)
        domains.add(row["domain"])
        topics.update(space_topics(row))
        if "genre" in row:
            genres.add(row["genre"]["id"])
        as_image(row, "en")
    if domains != {"painting", "space"} or len(genres) < 5 or genres & {"all", "legacy", *domains, *topics}:
        raise ValueError("Incomplete collection or reserved genre ID")
    for key in genres | domains | topics | {"all"}:
        if not all(data["categories"][key][lang].strip() for lang in ("en", "ru", "es", "ca")):
            raise ValueError(f"Missing label for {key}")


def digest(data):
    return sha256(json.dumps(data, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def read(path):
    envelope = json.loads(path.read_bytes())
    data = envelope["catalog"]
    if digest(data) != envelope["sha256"]:
        raise ValueError("Catalog checksum mismatch")
    validate(data)
    return data


def install(data, path):
    validate(data)
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        tmp = Path(stream.name)
    try:
        tmp.write_text(json.dumps({"sha256": digest(data), "catalog": data},
                                  indent=2, ensure_ascii=False) + "\n", encoding="utf8")
        read(tmp)
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def load(directory):
    path = directory / "collection.json"
    if path.is_file():
        try:
            return read(path)
        except (OSError, ValueError, LookupError, TypeError, AttributeError):
            logging.exception("Ignoring damaged local collection")
    return read(BUNDLED) if BUNDLED.is_file() else {"categories": {}, "records": []}


@dataclass(frozen=True)
class Selection:
    data: dict
    key: str
    language: str

    def records(self):
        return [as_image(row, self.language) for row in self.data["records"] if matches(row, self.key)]


def initial_key(library):
    # Old profiles keep their feeds until the user explicitly chooses a collection.
    return library.preference("collection_key") or (LEGACY if library.preference("catalog_selection") else "all")
