"""Shared controller and local-only document for both desktop gallery hosts."""

from concurrent.futures import ThreadPoolExecutor
from html import escape
import json
import logging
from math import ceil
from pathlib import Path
import re
from threading import Event
from time import monotonic

from . import __version__, REPOSITORY_URL, collection
from .gallery import Gallery, ThumbnailDeferred, ThumbnailDownloads, resize, thumbnail
from .localization import STRINGS
from .photography import LICENSES, supported_terms


CREDIT_LABELS = {
    "en": ("Source and license", "License terms"),
    "ru": ("Источник и лицензия", "Условия использования"),
    "es": ("Fuente y licencia", "Condiciones de uso"),
    "ca": ("Font i llicència", "Condicions d’ús"),
}


def card_byline(row, record):
    label = LICENSES[row["image"]["rights"]["status"]][0] if row["source"] == "commons" else ""
    return " · ".join(filter(None, (record.creator, record.date, label)))


UI = Path(__file__).resolve().parent / "assets/gallery"
if not UI.is_dir():
    UI = Path(__file__).resolve().parents[1] / "docs/design/prototype"


def document(model, **preferences):
    if any(not re.fullmatch(r"[a-z0-9_-]+", term) for terms in model.groups.values() for term in terms):
        raise ValueError("Invalid gallery category ID")
    topics = {key: {k: escape(v) for k, v in values.items()}
              for key, values in model.catalog["categories"].items()}
    payload = dict(works=list(model.works()), sections=["painting", "photography", "space"],
                   version=model.catalog["data_version"], photoLicenses=supported_terms(),
                   collections=model.catalog.get("thematic_collections", {}),
                   topics=topics, groups=model.groups, profile={**model.profile(), **preferences}, appVersion=__version__)
    data = json.dumps(payload, ensure_ascii=False).replace("<", "\\u003c")
    html = (UI / "index.html").read_text(encoding="utf-8")
    head = html[:html.index("<link ")]
    body = html[html.index("<body>"):html.index("</body>")]
    scripts = "\n".join((UI / name).read_text(encoding="utf-8")
                        for name in ("labels.js", "native.js", "atlas.js"))
    css = (UI / "atlas.css").read_text(encoding="utf-8")
    policy = "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src atlas:"
    if preferences.get("windows"):
        policy = policy.replace("img-src atlas:", "img-src 'self'")
    return (head + f'<meta http-equiv="Content-Security-Policy" content="{policy}">'
            + f"<style>{css}</style></head>{body}<script>window.atlasClient={data};\n"
            + scripts + "</script></body></html>")


class GalleryController:
    def __init__(self, directory, apply):
        self.directory = directory
        self.model = Gallery(directory)
        self.apply = apply
        self.info = self.tray = self.shortcut = None
        self.card_display = None
        self.busy = self.ready = self.closing = False
        self.stop = Event()
        self.timer = 0
        self.deadline = 0
        self.remaining = self.model.minutes * 60
        self.worker = ThreadPoolExecutor(1)
        self.images = ThreadPoolExecutor(3)
        self.downloads = ThumbnailDownloads()
        self.pending = {}
        self.refreshing = False

    def initialize(self):
        if self.auto and self.applied_id is None:
            self.change(automatic=True)
        else:
            self.schedule()
        self.later(12000, self.refresh_catalog)

    def external(self, uri):
        return uri == REPOSITORY_URL or any(
            uri in (r["record_url"], r["image"]["rights"]["terms_url"]) for r in self.model.rows.values())

    def refresh_catalog(self):
        if self.closing:
            return
        self.later(900000, self.refresh_catalog)
        if self.refreshing or self.busy:
            return
        self.refreshing = True
        future = self.images.submit(collection.refresh, self.directory, self.model.catalog["data_version"])
        future.add_done_callback(lambda f: self.dispatch(self.refreshed, f))

    def refreshed(self, future):
        if self.closing:
            return
        if self.busy or self.pending:
            self.later(500, self.refreshed, future)
            return
        self.refreshing = False
        try:
            if not future.result():
                return
            model = Gallery(self.directory)
        except Exception:
            logging.warning("Retaining current catalog", exc_info=True)
            return
        self.model.library.close()
        self.model = model
        if not self.auto:
            self.schedule()
        if self.info:
            if self.applied_id is None:
                self.toggle_info()
            else:
                self.fill_info()
        self.reload()

    def shutdown(self):
        self.closing = True
        self.stop.set()
        if self.tray:
            self.tray.stop()
        if self.timer:
            self.cancel(self.timer)
        self.images.shutdown(wait=False, cancel_futures=True)
        self.worker.shutdown(wait=False, cancel_futures=True)
        self.model.library.close()

    @property
    def strings(self):
        return STRINGS[self.model.language]

    @property
    def auto(self):
        return self.model.auto

    @property
    def applied_id(self):
        return self.model.current

    def favorite_label(self, item):
        return self.strings["favorite_remove" if item in self.model.favorites else "favorite_add"]

    def image_request(self, kind, item, respond):
        if item not in self.model.rows or kind not in ("preview", "thumb"):
            respond(b"")
            return
        cache_key = (kind, item)
        if cache_key in self.pending:
            self.pending[cache_key].append(respond)
            return
        self.pending[cache_key] = [respond]
        if kind == "preview":
            future = self.worker.submit(self.preview, item)
        else:
            future = self.images.submit(thumbnail, self.directory, item, self.model.rows[item], self.downloads)
        future.add_done_callback(lambda f: self.dispatch(self.image_ready, cache_key, f))

    def preview(self, item):
        _, path, _ = self.model.prepare(item, stop=self.stop)
        return resize(path, 1600)

    def image_ready(self, key, future):
        try:
            data = future.result()
        except ThumbnailDeferred as deferred:
            data = b""
            if self.ready and not self.closing:
                try:
                    self.evaluate(f"deferThumbnail('{key[1]}', {ceil(deferred.seconds * 1000)})")
                except Exception:
                    logging.warning("Could not notify the gallery of a cooldown", exc_info=True)
        except Exception as error:
            logging.warning("Image %s failed (%s)", key, type(error).__name__)
            data = b""
        for request in self.pending.pop(key):
            request(data)

    def send(self, action, **data):
        if self.tray:
            self.tray.update()
        if self.ready and not self.closing:
            payload = dict(action=action, active=self.auto, seconds=max(0, self.deadline-monotonic()),
                           eligible=list(map(str, self.model.eligible())), **data)
            self.evaluate(f"receive({json.dumps(payload)})")

    def handle(self, data):
        action = data["action"]
        if action == "ready":
            logging.info("Desktop gallery initialized")
            if self.model.library.preference("gallery_initialized") != __version__:
                self.model.library.set_preference("gallery_initialized", __version__)
            self.ready = True
            # A cached wallpaper can finish between document creation and the ready message.
            if self.applied_id is None:
                self.send("toggle")
            else:
                self.send("applied", id=str(self.applied_id), style=self.model.applied_style,
                          manual=False, previous=False)
            if self.shortcut:
                self.shortcut_changed()
            logging.info("Gallery ready: %d works, %d eligible, interval %d, active %s",
                         len(self.model.rows), len(self.model.eligible()), self.model.minutes, self.auto)
        elif action == "bind":
            self.start_shortcut(data.get("key"))
        elif action == "unbind":
            self.unbind()
        elif action == "startup":
            try:
                self.change_startup(data["enabled"])
            except OSError:
                logging.warning("Startup unavailable", exc_info=True)
            self.send("startup", enabled=self.startup_enabled())
        elif action == "view":
            self.model.set_view(data["size"])
        elif action == "follow":
            self.model.library.set_preference("follow_pointer", "1" if data["enabled"] else "0")
        elif action == "info":
            self.toggle_info()
        elif action in ("apply", "previous"):
            item = int(data["id"])
            if action == "apply" and item == self.applied_id and self.model.applied_style == self.model.style:
                return
            if item in self.model.rows and (action != "previous" or item in self.model.eligible()):
                self.change(item, previous=action == "previous")
        elif action == "skip":
            self.next_wallpaper()
        elif action == "toggle":
            self.toggle_rotation()
        elif action in ("favorite", "exclude"):
            self.mark(int(data["id"]), action == "favorite", data["enabled"])
        elif action == "save":
            old = self.model.minutes, self.auto
            language = self.model.language
            self.model.save(data)
            if old != (self.model.minutes, self.auto):
                self.schedule()
            if self.info and self.model.language != language:
                self.fill_info()
            self.send("save")

    def mark(self, item, favorite, enabled):
        self.model.mark(item, favorite, enabled)
        if not self.auto:
            self.schedule()
        actual = item in (self.model.favorites if favorite else self.model.excluded)
        self.send("favorite" if favorite else "exclude", id=str(item), enabled=actual)

    def favorite_wallpaper(self):
        if self.applied_id is None:
            return
        self.mark(self.applied_id, True, self.applied_id not in self.model.favorites)

    def exclude_wallpaper(self):
        if self.applied_id is None:
            return
        self.mark(self.applied_id, False, True)

    def schedule(self, seconds=None):
        if self.timer:
            self.cancel(self.timer)
            self.timer = 0
        if self.auto:
            delay = self.model.minutes * 60 if seconds is None else seconds
            self.deadline = monotonic() + delay
            self.timer = self.later(max(1, round(delay * 1000)), self.automatic)

    def automatic(self):
        self.timer = 0
        if not self.busy and self.auto:
            self.change(automatic=True)
        return False

    def toggle_rotation(self):
        if self.auto:
            self.remaining = max(1, self.deadline - monotonic())
        self.model.auto = not self.auto and bool(self.model.eligible())
        self.model.library.set_preference("rotation_enabled", str(int(self.auto)))
        self.schedule(self.remaining)
        self.send("toggle")

    def next_wallpaper(self):
        self.change()

    def change(self, item=None, *, automatic=False, previous=False):
        if self.busy or (item is None and not self.model.eligible()):
            return
        self.busy = True
        self.send("busy")
        selection = self.model.selection() if item is None else None
        style = self.model.style
        future = self.worker.submit(self.model.prepare, item, selection, self.stop)
        future.add_done_callback(lambda f: self.dispatch(
            self.prepared, f, item, automatic, previous, style))

    def prepared(self, future, requested, automatic, previous, style):
        try:
            item, path, turn = future.result()
        except Exception:
            self.failed(requested)
            return
        if self.stop.is_set() or (automatic and not self.auto) or ((requested is None or previous) and item not in self.model.eligible()):
            self.busy = False
            self.schedule()
            self.send("cancel")
            return
        future = self.worker.submit(self.apply, path, style)
        future.add_done_callback(lambda f: self.dispatch(self.finished, f, item, style, automatic, previous, turn))

    def failed(self, item):
        logging.warning("Wallpaper unchanged", exc_info=True)
        self.busy = False
        if not self.timer:
            self.schedule()
        self.send("error", id=str(item))

    def finished(self, future, item, style, automatic, previous, turn):
        try:
            future.result()
            self.model.commit(item, style, turn)
        except Exception:
            self.failed(item)
            return
        self.busy = False
        self.remaining = self.model.minutes * 60
        self.schedule()
        if self.info:
            self.fill_info()
        self.send("applied", id=str(item), style=style, manual=not automatic, previous=previous)
        logging.info("Wallpaper applied, automatic=%s", automatic)
