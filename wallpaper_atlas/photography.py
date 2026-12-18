"""Image-specific terms for reviewed Commons photographs."""

import re
from urllib.parse import unquote, urlsplit

# These two values define the on-disk section understood by Atlas 0.4.0.
GALLERY_040 = frozenset({"CC-BY-4.0", "CC0-1.0"})
LICENSES = {"CC0-1.0": ("CC0 1.0", "https://creativecommons.org/publicdomain/zero/1.0/")}
for family in ("BY", "BY-SA"):
    for version in ("1.0", "2.0", "2.5", "3.0", "4.0"):
        LICENSES[f"CC-{family}-{version}"] = (
            f"CC {family} {version}", f"https://creativecommons.org/licenses/{family.lower()}/{version}/")

CHANGES = {
    "en": ("Earlier changes", "Atlas resizes the preview and fits the photo to the screen with a background when needed."),
    "ru": ("Ранее внесённые изменения", "Atlas уменьшает превью и вписывает снимок в экран, при необходимости добавляя фон."),
    "es": ("Cambios anteriores", "Atlas reduce la vista previa y ajusta la foto a la pantalla con un fondo si hace falta."),
    "ca": ("Canvis anteriors", "Atlas redueix la previsualització i ajusta la foto a la pantalla amb un fons si cal."),
}

SHARING = {
    "en": ("Original title", "When sharing, keep the credit, source, notices and license link. Describe your changes.",
           "For a public adaptation, use {label} for your contribution too (ShareAlike)."),
    "ru": ("Исходное название", "При публикации сохраните авторство, источник, уведомления и ссылку на лицензию. Укажите свои изменения.",
           "Если публикуете переработку, используйте {label} и для своего вклада (ShareAlike)."),
    "es": ("Título original", "Al compartir, conserva los créditos, la fuente, los avisos y el enlace a la licencia. Indica tus cambios.",
           "Si publicas una adaptación, usa también {label} para tu aportación (CompartirIgual)."),
    "ca": ("Títol original", "En compartir, conserva els crèdits, la font, els avisos i l’enllaç a la llicència. Indica els canvis.",
           "Si publiques una adaptació, usa també {label} per a la teva aportació (CompartirIgual)."),
}


def supported_terms():
    families = {}
    for label, _ in LICENSES.values():
        name, version = label.rsplit(" ", 1)
        families.setdefault(name, []).append(version)
    return [f"{name} {', '.join(versions)}" for name, versions in families.items()]


def text(value):
    return isinstance(value, str) and bool(value.strip()) and "\x00" not in value


def eligible_photo(row):
    image = row["image"]
    rights = image["rights"]
    key = rights.get("license_id")
    if (row["domain"] != "photography" or "genre" in row or not text(key) or key not in LICENSES
            or rights["status"] != key or rights["terms_url"] != LICENSES[key][1]
            or rights.get("evidence_field") != "LicenseUrl" or rights["evidence_url"] != row["record_url"]
            or not text(row.get("credit_line")) or not text(row.get("holding_institution"))
            or not re.fullmatch(r"[1-9][0-9]*", row["record_id"])
            or not re.fullmatch(r"[0-9a-f]{64}", image.get("sha256", ""))
            or not all(type(image.get(k)) is int and image[k] > 0 for k in ("width", "height"))
            or image["width"] * image["height"] > 64_000_000):
        return False
    # Keep the licensor's title independent of the editable gallery translation.
    needs_title = key.startswith("CC-BY-") and not key.endswith("-4.0")
    if (needs_title or "original_title" in rights) and not text(rights.get("original_title")):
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


def source_credit(row, language):
    """Source attribution only. The user decides whether and how to share an adaptation."""
    rights = row["image"]["rights"]
    label, url = LICENSES[rights["status"]]
    lines = [rights.get("original_title") or row["title"]["original"]["text"], *row["creators"],
             row["credit_line"], row["holding_institution"], row["record_url"], *rights["notices"]]
    lines = list(dict.fromkeys(lines))
    if rights["changes"]:
        previous, _ = CHANGES.get(language, CHANGES["en"])
        lines.append(previous + " — " + " · ".join(rights["changes"]))
    lines.append(f"{label} · {url}")
    return "\n".join(lines)


def credit_text(row, language):
    rights = row["image"]["rights"]
    label, url = LICENSES[rights["status"]]
    previous, atlas = CHANGES.get(language, CHANGES["en"])
    title, share, alike = SHARING.get(language, SHARING["en"])
    lines = [row["credit_line"], row.get("holding_institution"), *rights["notices"]]
    if rights.get("original_title"):
        lines.append(f"{title} — {rights['original_title']}")
    if rights["changes"]:
        lines.append(previous + " — " + " · ".join(rights["changes"]))
    lines.append(atlas)
    if rights["status"].startswith("CC-BY-"):
        lines.append(share)
    if rights["status"].startswith("CC-BY-SA-"):
        lines.append(alike.format(label=label))
    lines.append(f"{label} · {url}")
    return "\n".join(dict.fromkeys(filter(None, lines)))
