"""Library and image operations for the desktop gallery."""

from contextlib import closing
from email.utils import parsedate_to_datetime
from hashlib import sha256
from html import escape
from io import BytesIO
import json
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryFile
from threading import Lock
from time import monotonic, time
from urllib.error import HTTPError
from urllib.parse import urlsplit, urlunsplit

from PIL import Image, ImageOps, UnidentifiedImageError

from . import collection
from .atlas import prepare_collection
from .composition import BACKGROUND_STYLES, DEFAULT_STYLE
from .library import Library
from .photography import LICENSES, credit_text, source_credit
from .sources import open_url


LANGUAGES = ("en", "ru", "es", "ca")
INTERVALS = (1, 5, 10, 15, 30, 60)
GALLERY_VIEWS = ("small", "normal", "large", "pair", "solo")


def translated(field):
    return "|".join(escape((collection.localized(field, lang) or "").replace("|", "｜"))
                    for lang in LANGUAGES)


def thumbnail_url(record):
    url = record["image"]["url"]
    parts = urlsplit(url)
    path = parts.path
    if record["source"] == "cma":
        path = path.replace("_print.jpg", "_web.jpg")
    elif record["source"] == "met":
        path = path.replace("/original/", "/web-large/")
    elif record["source"] in ("mnac", "commons") and "/commons/" in path and "/thumb/" not in path:
        path = path.replace("/commons/", "/commons/thumb/", 1) + "/500px-" + path.rsplit("/", 1)[1]
    elif record["source"] == "nasa":
        return urlunsplit(parts._replace(query="w=640"))
    return urlunsplit(parts._replace(path=path))


def resize(source, extent):
    with Image.open(source) as image:
        if image.width * image.height > 64_000_000:
            raise ValueError("Image too large")
        image.draft("RGB", (extent, extent))
        image.thumbnail((extent, extent), Image.Resampling.LANCZOS)
        output = BytesIO()
        ImageOps.exif_transpose(image).convert("RGB").save(output, "JPEG", quality=86)
        return output.getvalue()


def download_thumbnail(url):
    # Some sources serve the full original even when asked for a web preview.
    deadline = monotonic() + 12
    with TemporaryFile() as staging, open_url(url, "image/*", timeout=7) as stream:
        while chunk := stream.read1(65536):
            if monotonic() > deadline:
                raise TimeoutError("Preview download timed out")
            if staging.tell() + len(chunk) > 48 * 1024 * 1024:
                raise ValueError("Image exceeds download limit")
            staging.write(chunk)
        staging.seek(0)
        return resize(staging, 600)


class ThumbnailDeferred(Exception):
    """Tell the gallery when this source accepts another request."""

    def __init__(self, seconds):
        super().__init__(seconds)
        self.seconds = seconds


def retry_after(value):
    try:
        seconds = int(value) if value.isdecimal() else parsedate_to_datetime(value).timestamp() - time()
        return min(2_000_000, max(1, seconds))  # Keep the delay within a WebView timer.
    except (ValueError, TypeError, OverflowError, OSError):
        return 10


class ThumbnailDownloads:
    """Share server cooldowns across workers without sleeping in the pool."""

    def __init__(self):
        self.until = {}
        self.lock = Lock()

    def fetch(self, url):
        host = urlsplit(url).hostname
        with self.lock:
            remaining = self.until.get(host, 0) - monotonic()
        if remaining > 0:
            raise ThumbnailDeferred(remaining)
        try:
            return download_thumbnail(url)
        except HTTPError as error:
            error.close()
            if error.code not in (429, 503):
                raise
            delay = retry_after((error.headers or {}).get("Retry-After", "").strip())
            with self.lock:
                now = monotonic()
                self.until[host] = max(self.until.get(host, 0), now + delay)
                remaining = self.until[host] - now
            raise ThumbnailDeferred(remaining) from error


def thumbnail(directory, item, row, downloads=None):
    folder = directory / "thumbnails"
    folder.mkdir(exist_ok=True)
    key = row["image"].get("sha256") or sha256(row["image"]["url"].encode()).hexdigest()
    destination = folder / f"{key}.jpg"
    if destination.is_file():
        data = destination.read_bytes()
        if data.startswith(b"\xff\xd8") and data.endswith(b"\xff\xd9"):
            return data
    cached = directory / "images" / f"{item}.jpg"
    if cached.is_file():
        data = resize(cached, 600)
    else:
        original = row["image"]["url"]
        preview = thumbnail_url(row)
        downloads = downloads or ThumbnailDownloads()
        try:
            data = downloads.fetch(preview)
        except (HTTPError, UnidentifiedImageError) as error:
            # A missing rendition can use the original. Don't escalate a
            # timeout or server overload into a much larger download.
            if preview == original or (isinstance(error, HTTPError) and error.code not in (400, 403, 404, 410)):
                raise
            data = downloads.fetch(original)
    with NamedTemporaryFile(dir=folder, delete=False) as tmp:
        tmp.write(data)
    Path(tmp.name).replace(destination)
    return data


class Gallery:
    def __init__(self, directory):
        self.directory = directory
        self.catalog = collection.load(directory)
        if not self.catalog["records"]:
            raise ValueError("A validated Atlas catalog is required")
        self.groups = collection.category_groups(self.catalog)
        self.library = db = Library(directory)
        self.language = db.preference("language")
        if self.language not in LANGUAGES:
            self.language = "en"
        db.import_records([collection.as_image(row, self.language) for row in self.catalog["records"]])
        ids = {(r["source"], r["source_id"]): r["id"]
               for r in db.db.execute("SELECT id,source,source_id FROM images")}
        self.rows = {ids[r["source"], r["record_id"]]: r for r in self.catalog["records"]}
        applied = db.applied()
        self.current = applied["id"] if applied else None
        if self.current not in self.rows:
            self.current = None
        self.keys = collection.saved_categories(db)
        self.mine = {int(i) for i in json.loads(db.preference("gallery_set") or "[]") if int(i) in self.rows}
        self.manual = db.preference("gallery_mode") == "mine"
        self.excluded = {r["id"] for r in db.excluded()}
        self.favorites = {r[0] for r in db.db.execute("SELECT image_id FROM favorites")}
        self.style = db.preference("background_style")
        if self.style not in BACKGROUND_STYLES:
            self.style = DEFAULT_STYLE
        self.applied_style = db.preference("gallery_applied_style") or self.style
        if self.applied_style not in BACKGROUND_STYLES:
            self.applied_style = DEFAULT_STYLE
        db.set_preference("gallery_applied_style", self.applied_style)
        interval = db.preference("rotation_interval")
        self.minutes = int(interval) if interval in map(str, INTERVALS) else 5
        self.auto = db.preference("rotation_enabled") == "1" and bool(self.eligible())

    def eligible(self):
        if self.manual:
            return self.mine - self.excluded
        if not collection.Selection(self.catalog, self.keys, self.language).available():
            return set()
        return {key for key, row in self.rows.items()
                if key not in self.excluded and collection.selected(row, self.keys)}

    def set_view(self, size):
        if size not in GALLERY_VIEWS:
            raise ValueError("Invalid gallery view")
        self.library.set_preference("gallery_size", size)

    def profile(self):
        size = self.library.preference("gallery_size")
        previous = [str(row[0]) for row in self.library.db.execute("SELECT image_id FROM history ORDER BY id")
                    if row[0] in self.rows]
        if previous and previous[-1] == str(self.current):
            previous.pop()
        return dict(size=size if size in GALLERY_VIEWS else "pair",
                    language=self.language, current=str(self.current) if self.current else None, previous=previous, keys=self.keys,
                    mode="mine" if self.manual else "bySection", mine=list(map(str, self.mine)),
                    excluded=list(map(str, self.excluded)), favorites=list(map(str, self.favorites)),
                    follow=self.library.preference("follow_pointer") == "1",
                    minutes=self.minutes, active=self.auto, style=self.style, appliedStyle=self.applied_style,
                    weight=self.library.favorite_weight(), eligible=list(map(str, self.eligible())))

    def works(self):
        cached = {p.stem for p in self.library.cache.glob("*.jpg")}
        def order(key):
            return key != self.current, str(key) not in cached, sha256(str(key).encode()).digest()

        for item in sorted(self.rows, key=order):
            row = self.rows[item]
            record = collection.as_image(row, self.language)
            image = row["image"]
            yield dict(id=str(item), title=translated(row["title"]), caption=translated(row.get("description")),
                       artist=escape(record.creator or ""), date=escape(record.date or ""),
                       section=row["domain"], source=escape(record.page_url),
                       license=LICENSES[image["rights"]["status"]][0] if row["source"] == "commons" else "",
                       attribution={lang: escape(source_credit(row, lang)) for lang in LANGUAGES}
                       if row["source"] == "commons" else None,
                       credits={lang: escape(credit_text(row, lang).rsplit(" · ", 1)[0]) for lang in LANGUAGES}
                       if row["source"] == "commons" else None,
                       credit=escape(record.rights.rsplit(" · ", 1)[0].strip()),
                       terms=escape(image["rights"]["terms_url"]),
                       tags=list(collection.classifications(row)), image=f"atlas://thumb/{item}",
                       ratio=max(0.55, min(2.4, image.get("width", 1) / image.get("height", 1))))

    def save(self, data):
        lang, style, minutes, weight = (data[key] for key in ("language", "style", "minutes", "weight"))
        if lang not in LANGUAGES or style not in BACKGROUND_STYLES or minutes not in INTERVALS or weight not in (1, 2, 3, 5):
            raise ValueError("Invalid preferences")
        keys = tuple(data["keys"])
        if not all(isinstance(key, str) for key in keys):
            raise ValueError("Invalid category")
        self.keys = keys
        self.language, self.style, self.minutes = lang, style, minutes
        self.manual = data["mode"] == "mine"
        self.mine = {int(i) for i in data["mine"] if int(i) in self.rows}
        self.auto = bool(data["active"]) and bool(self.eligible())
        values = dict(language=lang, background_style=style, favorite_weight=str(weight),
                      rotation_interval=str(minutes), rotation_enabled=str(int(self.auto)),
                      collection_keys=json.dumps(keys), gallery_set=json.dumps(sorted(self.mine)),
                      gallery_mode="mine" if self.manual else "bySection")
        with self.library.db:
            self.library.db.executemany("INSERT OR REPLACE INTO preferences VALUES (?,?)", values.items())

    def mark(self, item, favorite, enabled):
        if item not in self.rows:
            raise ValueError("Unknown image")
        if favorite:
            if enabled and item in self.excluded:
                return
            self.library.set_favorite(item, enabled)
            group = self.favorites
        else:
            (self.library.block if enabled else self.library.restore)(item)
            group = self.excluded
        (group.add if enabled else group.discard)(item)
        if self.auto and not self.eligible():
            self.auto = False
            self.library.set_preference("rotation_enabled", "0")

    def selection(self):
        available = self.eligible()
        if not available:
            raise ValueError("Empty selection")
        data = dict(self.catalog, records=[self.rows[key] for key in available])
        return collection.Selection(data, "all", self.language)

    def prepare(self, item, selection=None, stop=None):
        with closing(Library(self.directory)) as db:
            if item is None:
                row, path = prepare_collection(db, selection, self.current, stop)
                item = row["id"]
                turn = row["turn"]
            else:
                turn = None
                if item not in self.rows:
                    raise ValueError("Unknown image")
                path = db.prepare(db.image(item), stop=stop)
            db.trim_cache(protected=path)
            return item, path, turn

    def commit(self, item, style, turn=None):
        self.library.mark_applied(item, turn=turn, remember=True)
        self.library.set_preference("gallery_applied_style", style)
        self.current, self.applied_style = item, style
