"""Reviewed selections. Legacy provider preferences remain independent."""
from collections import Counter
from dataclasses import dataclass
from datetime import date
from hashlib import sha256
import json
import logging
import re
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit

from .photography import GALLERY_040, credit_text, eligible_photo
from .sources import ImageRecord, https_url, open_url


BUNDLED = Path(__file__).with_name("assets") / "collection.json"
LEGACY = "legacy"
NASA_TERMS = "https://www.nasa.gov/nasa-brand-center/images-and-media/"
CATALOG_URL = "https://barabanovv.github.io/atlas-of-images/catalog/v1/"
CATALOG_LIMIT = 16 * 1024 * 1024


def eligible(row):
    image = row["image"]
    rights = image["rights"]
    if not all(https_url(url) for url in (image["url"], row["record_url"],
                                         rights.get("terms_url"), rights.get("evidence_url"))):
        return False
    if not rights.get("checked_on"):
        return False
    date.fromisoformat(rights["checked_on"])
    if row["source"] == "commons":
        return eligible_photo(row)
    host = urlsplit(image["url"]).hostname
    page = urlsplit(row["record_url"]).hostname
    if row["source"] == "mnac":
        return (row["domain"] == "painting" and host in {"upload.wikimedia.org", "thumb.wikimedia.org"}
                and page == "commons.wikimedia.org" and rights["status"] == "public-domain"
                and rights.get("evidence_field") == "LicenseShortName"
                and rights["evidence_url"] == row["record_url"]
                and rights["terms_url"] == row["record_url"] + "#Licensing")
    if row["source"] == "met":
        return (row["domain"] == "painting" and host == "images.metmuseum.org"
                and page == "www.metmuseum.org" and rights["status"] == "CC0-1.0"
                and rights.get("evidence_field") == "isPublicDomain"
                and rights["evidence_url"] == row["record_url"]
                and rights["terms_url"] == "https://www.metmuseum.org/hubs/open-access")
    if row["source"] == "cma":
        return (row["domain"] == "painting" and rights["status"] == "CC0-1.0"
                and host == "openaccess-cdn.clevelandart.org"
                and page in {"clevelandart.org", "www.clevelandart.org"}
                and rights["terms_url"] == "https://www.clevelandart.org/open-access"
                and rights["evidence_url"] == row["record_url"]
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
    if row["source"] == "commons":
        statement = credit_text(row, language)
    else:
        terms = {"CC0-1.0":"CC0 1.0", "public-domain":"Public domain", "other":"NASA Media Guidelines"}[rights["status"]]
        statement = f"{credit}\n{terms} · {rights['terms_url']}"
    return ImageRecord(row["source"], row["record_id"], localized(row["title"], language),
                       ", ".join(row.get("creators", [])), row.get("creation_date"),
                       localized(row.get("description"), language), row["record_url"],
                       row["image"]["url"], statement, row["image"].get("sha256"))


def space_topics(row):
    if row["domain"] != "space":
        return set()
    return {tag["id"] for tag in row.get("themes", []) if tag["id"].startswith("space-")}


def classifications(row):
    if "genre" in row:
        yield row["genre"]["id"]
    for tag in row.get("themes", []):
        yield tag["id"]
    for values in row.get("facets", {}).values():
        for tag in values:
            yield tag["id"]


def matches(row, key):
    domain, sep, term = key.partition("/")
    if sep:
        return row["domain"] == domain and term in classifications(row)
    return key in ("all", row["domain"]) or key in classifications(row)


def validate(data):
    if "additional_sections" in data or "extended_photography" in data:
        raise ValueError("Decode catalog sections before validation")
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
        facets = row.get("facets", {})
        if not isinstance(facets, dict) or not all(isinstance(values, list) for values in facets.values()):
            raise ValueError("Invalid catalog facets")
        if not all(isinstance(key, str) and key and "/" not in key for key in classifications(row)):
            raise ValueError("Invalid category ID")
        topics.update(space_topics(row))
        if "genre" in row:
            genres.add(row["genre"]["id"])
        for lang in ("en", "ru", "es", "ca"):
            card = as_image(row, lang)
            if not card.title.strip() or (card.description is not None and not card.description.strip()):
                raise ValueError("Empty catalog text")
    if (not {"painting", "space"} <= domains <= {"painting", "space", "photography"}
            or len(genres) < 5 or genres & {"all", "legacy", "photography", *domains, *topics}):
        raise ValueError("Incomplete collection or reserved genre ID")
    collections = data.get("thematic_collections", {})
    if not isinstance(collections, dict) or any(
        not isinstance(terms, list) or not all(isinstance(term, str) for term in terms)
        for terms in collections.values()
    ):
        raise ValueError("Invalid thematic collections")
    for key, labels in data["categories"].items():
        if not isinstance(labels, dict) or not all(isinstance(label, str) for label in labels.values()):
            raise ValueError(f"Invalid category labels for {key}")
    for key in genres | domains | topics | {"all"}:
        if not all(data["categories"][key][lang].strip() for lang in ("en", "ru", "es", "ca")):
            raise ValueError(f"Missing label for {key}")


def digest(data):
    return sha256(json.dumps(data, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def read(path):
    return decode(path.read_bytes())


def decode(content):
    envelope = json.loads(content)
    data = envelope["catalog"]
    if digest(data) != envelope["sha256"]:
        raise ValueError("Catalog checksum mismatch")
    sections = data.pop("additional_sections", {})
    if (not isinstance(sections, dict) or set(sections) - {"photography"}
            or any(row["domain"] == "photography" for row in data["records"])):
        raise ValueError("Invalid catalog sections")
    for container, key in ((sections, "photography"), (data, "extended_photography")):
        if key not in container:
            continue
        rows = container.pop(key)
        if not isinstance(rows, list) or not rows or any(
                not isinstance(row, dict) or row.get("domain") != "photography"
                or extended_photo(row) != (key == "extended_photography") for row in rows):
            raise ValueError("Invalid photography section")
        data["records"].extend(rows)
    validate(data)
    return data


def extended_photo(row):
    return row["domain"] == "photography" and row["image"]["rights"]["status"] not in GALLERY_040


def portable(data):
    """0.4.0 retains unknown catalog fields but rejects new additional_sections keys."""
    base, photos, extra = [], [], []
    for row in data["records"]:
        if extended_photo(row):
            extra.append(row)
        elif row["domain"] == "photography":
            photos.append(row)
        else:
            base.append(row)
    wire = dict(data, records=base)
    if extra:
        wire["extended_photography"] = extra
    if photos:
        wire["additional_sections"] = {"photography": photos}
    return wire


def manifest_counts(data):
    rows = data["records"]
    counts = Counter(row["domain"] for row in rows)
    extra = sum(map(extended_photo, rows))
    result = dict(records=len(rows) - counts["photography"], counts=counts)
    if counts["photography"]:
        result["total_records"] = len(rows) - extra  # Exactly what 0.4.0 validates.
    if extra:
        result["all_records"] = len(rows)
    return result


def check_manifest(data, manifest):
    expected = manifest_counts(data)
    if (data["data_version"] != manifest["data_version"] or expected["records"] != manifest["records"]
            or expected.get("total_records", expected["records"]) != manifest.get("total_records", manifest["records"])
            or expected.get("all_records") != manifest.get("all_records")
            or ("counts" in manifest and dict(expected["counts"]) != manifest["counts"])):
        raise ValueError("Unexpected catalog version or count")


def version(value):
    match = re.fullmatch(r"(\d{4}-\d{2}-\d{2})\.(\d{1,8})", value)
    if not match:
        raise ValueError("Invalid data version")
    return date.fromisoformat(match[1]), int(match[2])


def download(name, limit):
    url = CATALOG_URL + name
    with open_url(url, "application/json", timeout=12) as response:
        if response.geturl() != url:
            raise ValueError("Unexpected catalog redirect")
        content = response.read(limit + 1)
    if len(content) > limit:
        raise ValueError("Catalog exceeds size limit")
    return content


def refresh(directory, current):
    """Fetch data only. Keep the last working snapshot on any error."""
    manifest = json.loads(download("manifest.json", 16384))
    if manifest["schema_version"] != 1 or manifest["file"] != "collection.json":
        raise ValueError("Unsupported manifest")
    remote_version = version(manifest["data_version"])
    if current and remote_version <= version(current):
        return False
    content = download("collection.json", CATALOG_LIMIT)
    if sha256(content).hexdigest() != manifest["sha256"]:
        raise ValueError("Unexpected catalog checksum")
    data = decode(content)
    check_manifest(data, manifest)
    install(data, directory / "collection.json")
    return True


def install(data, path):
    validate(data)
    data = portable(data)
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        tmp = Path(stream.name)
    try:
        tmp.write_text(json.dumps({"sha256": digest(data), "catalog": data},
                                  indent=2, ensure_ascii=False) + "\n", encoding="utf8", newline="\n")
        if tmp.stat().st_size > CATALOG_LIMIT:
            raise ValueError("Catalog exceeds size limit")
        read(tmp)
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def load(directory):
    path = directory / "collection.json"
    if path.is_file():
        try:
            local = read(path)
            if BUNDLED.is_file():
                bundled = read(BUNDLED)
                try:
                    if version(bundled["data_version"]) > version(local["data_version"]):
                        return bundled
                except ValueError:
                    pass  # Local development snapshots can have non-release IDs.
            return local
        except (OSError, ValueError, LookupError, TypeError, AttributeError):
            logging.exception("Ignoring damaged local collection")
    return read(BUNDLED) if BUNDLED.is_file() else {"categories": {}, "records": []}


@dataclass(frozen=True)
class Selection:
    data: dict
    key: str | tuple[str, ...]
    language: str

    @property
    def keys(self):
        return (self.key,) if isinstance(self.key, str) else self.key

    def available(self):
        available = category_groups(self.data)
        allowed = {"all", *available}
        for domain, terms in available.items():
            allowed.update(terms)
            allowed.update(f"{domain}/{term}" for term in terms)
        return bool(self.data["records"] and self.keys and all(
            key in allowed or (key.startswith("!") and "/" in key and key[1:] in allowed
                               and key[1:].split("/")[0] in self.keys)
            for key in self.keys))

    def records(self):
        if not self.available():
            return []
        return [as_image(row, self.language) for row in self.data["records"]
                if selected(row, self.keys)]


def selected(row, keys):
    return (any(matches(row, key) for key in keys if not key.startswith("!"))
            and not any(matches(row, key[1:]) for key in keys if key.startswith("!")))


def category_groups(data):
    groups = {}
    for row in data["records"]:
        groups.setdefault(row["domain"], set()).update(classifications(row))
    labels = data["categories"]
    return {domain: tuple(key for key in labels if key in groups[domain] and
                          all(labels[key].get(lang, "").strip() for lang in ("en", "ru", "es", "ca")))
            for domain in labels if domain in groups}


def saved_categories(library):
    saved = library.preference("collection_keys")
    if saved is None:
        key = initial_key(library)
        return () if key == LEGACY else (key,)
    try:
        keys = json.loads(saved)
    except ValueError:
        return ()
    if not isinstance(keys, list) or not all(isinstance(k, str) and k for k in keys):
        return ()
    return tuple(dict.fromkeys(keys))


def initial_key(library):
    return library.preference("collection_key") or (LEGACY if library.preference("catalog_selection") else "all")
