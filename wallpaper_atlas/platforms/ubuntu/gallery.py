"""Source-only GTK client for testing the desktop gallery on Ubuntu."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from html import escape
import json
import logging
import re
from pathlib import Path
import signal
from threading import Event
from time import monotonic
from urllib.parse import urlsplit

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("WebKit2", "4.1")
from gi.repository import Gdk, Gio, GLib, Gtk, WebKit2

from ... import APP_NAME, collection
from ...gallery import Gallery, resize, thumbnail
from ...localization import STRINGS
from .identity import set_process_name
from .session import SnapSession
from .tray import UbuntuTray
from .wallpaper import set_wallpaper


UI = Path(__file__).resolve().parents[3] / "docs/design/prototype"
ICON = Path(__file__).resolve().parents[2] / "assets/atlas-icon.png"
TITLE = f"{APP_NAME} · 0.4.0 dev"


def document(model):
    if any(not re.fullmatch(r"[a-z0-9_-]+", term) for terms in model.groups.values() for term in terms):
        raise ValueError("Invalid gallery category ID")
    topics = {key: {k: escape(v) for k, v in values.items()}
              for key, values in model.catalog["categories"].items()}
    payload = dict(works=list(model.works()), sections=["painting", "photography", "space"],
                   topics=topics, groups=model.groups, profile=model.profile())
    data = json.dumps(payload, ensure_ascii=False).replace("<", "\\u003c")
    html = (UI / "index.html").read_text(encoding="utf-8")
    head = html[:html.index("<link ")]
    body = html[html.index("<body>"):html.index("</body>")]
    scripts = "\n".join((UI / name).read_text(encoding="utf-8")
                        for name in ("labels.js", "native.js", "atlas.js"))
    css = (UI / "atlas.css").read_text(encoding="utf-8")
    policy = "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src atlas:"
    return (head + f'<meta http-equiv="Content-Security-Policy" content="{policy}">'
            + f"<style>{css}</style></head>{body}<script>window.atlasClient={data};\n"
            + scripts + "</script></body></html>")


def respond(request, data):
    stream = Gio.MemoryInputStream.new_from_bytes(GLib.Bytes.new(data))
    request.finish(stream, len(data), "image/jpeg")


class Client:
    def __init__(self, directory, *, apply=set_wallpaper):
        self.directory = directory
        self.model = Gallery(directory)
        self.apply = apply
        self.window = Gtk.Window(title=TITLE)
        self.window.set_default_size(1440, 810)
        self.window.set_icon_from_file(str(ICON))
        self.window.set_position(Gtk.WindowPosition.CENTER)
        self.window.connect("delete-event", self.hide)
        self.window.connect("map-event", self.mapped)
        self.window.connect("destroy", self.quit)
        self.info = self.tray = self.shortcut = None
        self.busy = self.ready = self.closing = False
        self.stop = Event()
        self.timer = 0
        self.deadline = 0
        self.remaining = self.model.minutes * 60
        self.worker = ThreadPoolExecutor(1)
        self.images = ThreadPoolExecutor(3)
        self.pending = {}
        context = WebKit2.WebContext.new_ephemeral()
        context.register_uri_scheme("atlas", self.image_request)
        self.view = WebKit2.WebView.new_with_context(context)
        manager = self.view.get_user_content_manager()
        manager.connect("script-message-received::atlas", self.message)
        manager.register_script_message_handler("atlas")
        self.view.connect("decide-policy", self.policy)
        self.window.add(self.view)
        self.view.load_html(document(self.model), "about:blank")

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

    def mapped(self, *_):
        logging.info("Desktop window mapped at %dx%d", *self.window.get_size())

    def show_window(self):
        self.window.show_all()
        self.window.present()
        self.view.grab_focus()

    def hide(self, *_):
        if not self.tray or not self.tray.ready.is_set():
            self.quit()
        else:
            self.window.hide()
        return True

    def quit(self, *_):
        if self.closing:
            return
        if self.busy:
            self.stop.set()
            GLib.timeout_add(200, self.quit)
            return
        self.closing = True
        self.stop.set()
        if self.shortcut:
            self.shortcut.close()
        if self.tray:
            self.tray.stop()
        if self.timer:
            GLib.source_remove(self.timer)
        self.images.shutdown(wait=False, cancel_futures=True)
        self.worker.shutdown(wait=False, cancel_futures=True)
        self.model.library.close()
        Gtk.main_quit()

    def policy(self, view, decision, kind):
        if kind not in (WebKit2.PolicyDecisionType.NAVIGATION_ACTION,
                        WebKit2.PolicyDecisionType.NEW_WINDOW_ACTION):
            return False
        action = decision.get_navigation_action()
        uri = action.get_request().get_uri()
        if uri == "about:blank":
            return False
        decision.ignore()
        if action.is_user_gesture() and any(uri == r["record_url"] for r in self.model.rows.values()):
            Gio.AppInfo.launch_default_for_uri(uri, None)
        return True

    def image_request(self, request):
        url = urlsplit(request.get_uri())
        key = url.path.strip("/")
        if not key.isdecimal() or int(key) not in self.model.rows or url.netloc not in ("preview", "thumb"):
            respond(request, b"")
            return
        item = int(key)
        cache_key = (url.netloc, item)
        if cache_key in self.pending:
            self.pending[cache_key].append(request)
            return
        self.pending[cache_key] = [request]
        if url.netloc == "preview":
            future = self.worker.submit(self.preview, item)
        else:
            future = self.images.submit(thumbnail, self.directory, item, self.model.rows[item])
        future.add_done_callback(lambda f: GLib.idle_add(self.image_ready, cache_key, f))

    def preview(self, item):
        _, path = self.model.prepare(item, stop=self.stop)
        return resize(path, 1600)

    def image_ready(self, key, future):
        try:
            data = future.result()
        except Exception as error:
            logging.warning("Image %s failed (%s)", key, type(error).__name__)
            data = b""
        for request in self.pending.pop(key):
            respond(request, data)

    def send(self, action, **data):
        if self.tray:
            self.tray.update()
        if self.ready and not self.closing:
            payload = dict(action=action, active=self.auto, seconds=max(0, self.deadline-monotonic()),
                           eligible=list(map(str, self.model.eligible())), **data)
            self.view.evaluate_javascript(f"receive({json.dumps(payload)})", -1, None, None, None, None)

    def message(self, manager, result):
        try:
            self.handle(json.loads(result.get_js_value().to_string()))
        except Exception:
            logging.exception("Gallery command failed")
            self.send("error")

    def handle(self, data):
        action = data["action"]
        if action == "ready":
            self.ready = True
            self.schedule()
            logging.info("Gallery ready: %d works, %d eligible, interval %d, active %s",
                         len(self.model.rows), len(self.model.eligible()), self.model.minutes, self.auto)
        elif action == "info":
            self.toggle_info()
        elif action in ("apply", "previous"):
            item = int(data["id"])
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
            self.model.save(data)
            if old != (self.model.minutes, self.auto):
                self.schedule()
            if self.info:
                self.fill_info()
            self.send("save")

    def mark(self, item, favorite, enabled):
        self.model.mark(item, favorite, enabled)
        if not self.auto:
            self.schedule()
        actual = item in (self.model.favorites if favorite else self.model.excluded)
        self.send("favorite" if favorite else "exclude", id=str(item), enabled=actual)

    def favorite_wallpaper(self):
        self.mark(self.applied_id, True, self.applied_id not in self.model.favorites)

    def exclude_wallpaper(self):
        self.mark(self.applied_id, False, True)

    def schedule(self, seconds=None):
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = 0
        if self.auto:
            delay = self.model.minutes * 60 if seconds is None else seconds
            self.deadline = monotonic() + delay
            self.timer = GLib.timeout_add(max(1, round(delay * 1000)), self.automatic)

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
        future.add_done_callback(lambda f: GLib.idle_add(
            self.prepared, f, item, automatic, previous, style))

    def prepared(self, future, requested, automatic, previous, style):
        try:
            item, path = future.result()
        except Exception:
            self.failed(requested)
            return
        if self.stop.is_set() or (automatic and not self.auto) or ((requested is None or previous) and item not in self.model.eligible()):
            self.busy = False
            self.schedule()
            self.send("cancel")
            return
        future = self.worker.submit(self.apply, path, style)
        future.add_done_callback(lambda f: GLib.idle_add(self.finished, f, item, style, automatic, previous))

    def failed(self, item):
        logging.warning("Wallpaper unchanged", exc_info=True)
        self.busy = False
        if not self.timer:
            self.schedule()
        self.send("error", id=str(item))

    def finished(self, future, item, style, automatic, previous):
        try:
            future.result()
            self.model.commit(item, style)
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


    def toggle_info(self):
        if self.info:
            self.info.destroy()
        else:
            self.show_wallpaper_info()

    def fill_info(self):
        row = self.model.rows[self.applied_id]
        record = collection.as_image(row, self.model.language)
        self.info.set_title(self.strings["tray_about"])
        self.heading.set_text(record.title)
        self.author.set_text(" · ".join(filter(None, (record.creator, record.date))))
        self.caption.set_text(record.description or "")
        self.credit.set_text(record.rights)

    def show_wallpaper_info(self):
        if self.info:
            self.info.present()
            return
        self.info = Gtk.Window()
        self.info.set_icon_from_file(str(ICON))
        self.info.set_default_size(565, -1)
        self.info.set_position(Gtk.WindowPosition.MOUSE)
        self.info.connect("destroy", lambda *_: setattr(self, "info", None))
        self.info.connect("key-press-event", self.info_key)
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_propagate_natural_height(True)
        scroll.set_max_content_height(755)
        self.info.add(scroll)
        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        body.set_name("label-card")
        scroll.add(body)
        css = Gtk.CssProvider()
        css.load_from_data(b"""
            #label-card {background:#fffcf6; padding:32px 38px;}
            label {color:#302822; font-size:17px;}
            #artist, #brand {color:#622d3b; font-size:17px;}
            #brand {font:22px 'Liberation Serif'; border-bottom:1px solid #ded7cd; padding-bottom:16px;}
            #title {font:36px 'Liberation Serif';}
            #credit {font-size:14px; color:#66594f; border-top:1px solid #ded7cd; padding-top:16px;}
        """)
        body.get_style_context().add_provider(css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

        def label(name):
            element = Gtk.Label(xalign=0)
            element.set_name(name)
            element.set_line_wrap(True)
            element.set_line_wrap_mode(2)
            element.set_max_width_chars(46)
            element.set_selectable(True)
            element.get_style_context().add_provider(css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
            body.pack_start(element, False, False, 0)
            return element

        label("brand").set_text(APP_NAME)
        self.heading = label("title")
        self.author = label("artist")
        self.caption = label("caption")
        self.credit = label("credit")
        self.fill_info()
        self.info.show_all()
        self.info.set_focus(None)
        self.info.present()

    def info_key(self, window, event):
        if event.keyval == Gdk.KEY_Escape or (event.keyval in (Gdk.KEY_i, Gdk.KEY_I)
                and event.state & Gdk.ModifierType.CONTROL_MASK
                and event.state & Gdk.ModifierType.SHIFT_MASK):
            window.destroy()
            return True
        return False

    def attach(self, session, shortcut):
        self.tray = GalleryTray(self)
        self.tray.update()
        if shortcut and self.model.library.preference("portal_shortcut") == "1":
            from .portal import PortalShortcut
            self.shortcut = PortalShortcut(Gio.bus_get_sync(Gio.BusType.SESSION), self.toggle_info,
                                           self.shortcut_changed)
            self.shortcut.start(self.strings["tray_about"])

        def check():
            if session.take_activation():
                self.show_window()
            return not self.closing

        GLib.timeout_add(500, check)

    def shortcut_changed(self):
        logging.info("Desktop shortcut active=%s pending=%s", bool(self.shortcut.trigger), self.shortcut.pending)


class GalleryTray(UbuntuTray):
    def activate(self, item, command):
        command()

    def connection_changed(self, indicator, connected):
        if connected:
            self.ready.set()
        elif self.ready.is_set():
            self.ready.clear()
            self.desktop.show_window()


def main():
    parser = argparse.ArgumentParser(description=TITLE)
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--shortcut", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    GLib.set_prgname("atlas-of-images")
    GLib.set_application_name(TITLE)
    set_process_name()
    session = SnapSession.register(args.data_dir, False)
    if session is None:
        return
    client = Client(args.data_dir)
    client.attach(session, args.shortcut)
    client.show_window()
    GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGTERM, client.quit)
    Gtk.main()


if __name__ == "__main__":
    main()
