"""Image-specific terms for reviewed Commons photographs."""

import re
from urllib.parse import unquote, urlsplit

LICENSES = {
    "CC-BY-4.0": ("CC BY 4.0", "https://creativecommons.org/licenses/by/4.0/"),
    "CC0-1.0": ("CC0 1.0", "https://creativecommons.org/publicdomain/zero/1.0/"),
}

CHANGES = {
    "en": ("Earlier changes", "Atlas resizes the preview and fits the photo to the screen with a background when needed."),
    "ru": ("Ранее внесённые изменения", "Atlas уменьшает превью и вписывает снимок в экран, при необходимости добавляя фон."),
    "es": ("Cambios anteriores", "Atlas reduce la vista previa y ajusta la foto a la pantalla con un fondo si hace falta."),
    "ca": ("Canvis anteriors", "Atlas redueix la previsualització i ajusta la foto a la pantalla amb un fons si cal."),
}


def text(value):
    return isinstance(value, str) and bool(value.strip()) and "\x00" not in value


def eligible_photo(row):
    image = row["image"]
    rights = image["rights"]
    key = rights.get("license_id")
    if (row["domain"] != "photography" or "genre" in row or key not in LICENSES
            or rights["status"] != key or rights["terms_url"] != LICENSES[key][1]
            or rights.get("evidence_field") != "LicenseUrl" or rights["evidence_url"] != row["record_url"]
            or not text(row.get("credit_line")) or not text(row.get("holding_institution"))
            or not re.fullmatch(r"[1-9][0-9]*", row["record_id"])
            or not re.fullmatch(r"[0-9a-f]{64}", image.get("sha256", ""))
            or not all(type(image.get(k)) is int and image[k] > 0 for k in ("width", "height"))
            or image["width"] * image["height"] > 64_000_000):
        return False
    if not row.get("creators"):
        return False
    for values in (row["creators"], rights.get("notices"), rights.get("changes")):
        if not isinstance(values, list) or not all(map(text, values)):
            return False
    page, file = urlsplit(row["record_url"]), urlsplit(image["url"])
    if (page.netloc != "commons.wikimedia.org" or file.netloc != "upload.wikimedia.org"
            or page.query or page.fragment or file.query or file.fragment):
        return False
    name = unquote(page.path).removeprefix("/wiki/File:")
    path = unquote(file.path)
    return (page.path.startswith("/wiki/File:") and "/" not in name and "\\" not in name
            and re.fullmatch(r"/wikipedia/commons/[a-f0-9]/[a-f0-9]{2}/[^/]+\.jpe?g", path, re.I) is not None
            and path.rsplit("/", 1)[1] == name)


def credit_text(row, language):
    rights = row["image"]["rights"]
    label, url = LICENSES[rights["status"]]
    previous, atlas = CHANGES.get(language, CHANGES["en"])
    lines = [row["credit_line"], row.get("holding_institution"), *rights["notices"]]
    if rights["changes"]:
        lines.append(previous + " — " + " · ".join(rights["changes"]))
    lines.extend((atlas, f"{label} · {url}"))
    return "\n".join(dict.fromkeys(filter(None, lines)))
