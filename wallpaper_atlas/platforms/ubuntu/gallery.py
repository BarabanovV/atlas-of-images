"""GTK gallery and reading card for Ubuntu."""

import argparse
import json
import logging
from pathlib import Path
import signal
from urllib.parse import urlsplit

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("WebKit2", "4.1")
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk, WebKit2

from ... import APP_NAME, collection
from ...branding import icon_image
from ...gallery_controller import GalleryController, document
from ...library import data_directory
from .startup import is_snap, set_startup, startup_enabled
from ...photography import LICENSES
from .gallery_session import card_display, center_card, prepare_card, register_shortcut_bus, target_monitor
from .identity import set_process_name
from .session import SnapSession
from .tray import UbuntuTray
from .wallpaper import set_wallpaper


TITLE = APP_NAME


CREDIT_LABELS = {
    "en": ("Source and license", "License terms"),
    "ru": ("Источник и лицензия", "Условия использования"),
    "es": ("Fuente y licencia", "Condiciones de uso"),
    "ca": ("Font i llicència", "Condicions d’ús"),
}


def icon(size):
    pixels = GLib.Bytes.new(icon_image(size).convert("RGBA").tobytes())
    return GdkPixbuf.Pixbuf.new_from_bytes(pixels, GdkPixbuf.Colorspace.RGB, True, 8, size, size, size * 4)


def respond(request, data):
    stream = Gio.MemoryInputStream.new_from_bytes(GLib.Bytes.new(data))
    request.finish(stream, len(data), "image/jpeg")


class Client(GalleryController):
    dispatch = staticmethod(GLib.idle_add)
    later = staticmethod(GLib.timeout_add)
    cancel = staticmethod(GLib.source_remove)

    def startup_enabled(self):
        return startup_enabled(self.directory)

    def change_startup(self, enabled):
        set_startup(self.directory, enabled)

    def reload(self):
        self.ready = False
        html = document(self.model, startup=self.startup_enabled())
        self.view.load_html(html, "about:blank")

    def evaluate(self, script):
        self.view.evaluate_javascript(script, -1, None, None, None, None)

    def __init__(self, directory, *, apply=set_wallpaper):
        super().__init__(directory, apply)
        self.window = Gtk.Window(title=TITLE)
        display = Gdk.Display.get_default()
        monitor = display.get_primary_monitor() or display.get_monitor(0)
        area = monitor.get_workarea()
        self.window.set_default_size(min(area.width, max(960, round(area.width * .75))),
                                     min(area.height - 60, max(620, round(area.height * .75))))
        self.window.set_icon(icon(64))
        self.window.set_position(Gtk.WindowPosition.CENTER)
        self.window.connect("delete-event", self.hide)
        self.window.connect("map-event", self.mapped)
        self.window.connect("destroy", self.quit)
        context = WebKit2.WebContext.new_ephemeral()
        context.register_uri_scheme("atlas", self.request)
        self.view = WebKit2.WebView.new_with_context(context)
        if is_snap():
            self.view.get_settings().set_hardware_acceleration_policy(WebKit2.HardwareAccelerationPolicy.NEVER)
        manager = self.view.get_user_content_manager()
        manager.connect("script-message-received::atlas", self.message)
        manager.register_script_message_handler("atlas")
        self.view.connect("decide-policy", self.policy)
        self.window.add(self.view)
        self.reload()
        self.initialize()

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
            logging.info("Desktop window hidden in tray")
        return True

    def quit(self, *_):
        if self.closing:
            return
        if self.busy:
            self.stop.set()
            GLib.timeout_add(200, self.quit)
            return
        if self.shortcut:
            self.shortcut.close()
            if not is_snap():
                self.shortcut.bus.close_sync(None)
        self.shutdown()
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
        if action.is_user_gesture() and self.external(uri):
            Gio.AppInfo.launch_default_for_uri(uri, None)
        return True

    def request(self, request):
        url = urlsplit(request.get_uri())
        key = url.path.strip("/")
        super().image_request(url.netloc, int(key) if key.isdecimal() else -1, lambda data: respond(request, data))

    def message(self, manager, result):
        try:
            self.handle(json.loads(result.get_js_value().to_string()))
        except Exception:
            logging.exception("Gallery command failed")
            self.send("error")

    def toggle_info(self):
        if self.info:
            self.info.destroy()
        else:
            self.show_wallpaper_info()

    def fill_info(self):
        row = self.model.rows[self.applied_id]
        record = collection.as_image(row, self.model.language)
        self.info.set_title(self.strings["tray_about"])
        self.close_card.set_tooltip_text(self.strings["close"])
        self.close_card.get_accessible().set_name(self.strings["close"])
        self.heading.set_text(record.title)
        label = LICENSES[row["image"]["rights"]["status"]][0] if row["source"] == "commons" else ""
        self.author.set_text(" · ".join(filter(None, (record.creator, record.date, label))))
        self.caption.set_text(record.description or "")
        heading, terms = CREDIT_LABELS[self.model.language]
        self.provenance.get_label_widget().set_text(heading)
        self.provenance.set_expanded(False)
        self.credit.set_text(record.rights.rsplit(" · ", 1)[0].strip())
        self.source.set_label(self.strings["source"])
        self.source.set_uri(record.page_url)
        self.terms.set_label(terms)
        self.terms.set_uri(row["image"]["rights"]["terms_url"])
        if self.info.get_visible():
            GLib.idle_add(self.fit_info)

    def show_wallpaper_info(self):
        if self.applied_id is None:
            return
        if self.info:
            self.info.present()
            return
        if self.card_display is None:
            self.card_display = card_display()
        self.info = window = Gtk.Window()
        window.set_screen(self.card_display.get_default_screen())
        self.info.set_icon(icon(64))
        self.info.set_default_size(565, -1)

        def closed(*_):
            self.info = self.fit_info = None

        window.connect("destroy", closed)
        self.info.connect("key-press-event", self.info_key)
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_propagate_natural_height(True)
        self.info.add(scroll)
        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        body.set_name("label-card")
        scroll.add(body)
        css = Gtk.CssProvider()
        css.load_from_data(b"""
            #label-card {background:#fffcf6; padding:22px 30px 24px;}
            #card-header {background:#f5f0e7; color:#622d3b; padding:5px 12px 5px 22px;
                          min-height:36px; border-bottom:1px solid #ded7cd; box-shadow:none;}
            #card-close {min-width:30px; min-height:30px; padding:0; color:#622d3b;
                         border-radius:15px; border:0; background:none; box-shadow:none;}
            #card-close:hover {background:#eae4db;}
            label {color:#272320; font-size:16px; text-shadow:none;}
            #brand {font:19px 'Liberation Serif'; color:#622d3b;}
            #artist {color:#622d3b; font-size:15px;}
            #title {font:28px 'Liberation Serif';}
            #credit {font-size:14px; color:#66594f;}
            expander {border-top:1px solid #ded7cd; padding-top:12px; margin-top:4px;}
            #source-title, expander, button.link label {font-size:14px; color:#622d3b;}
        """)
        body.get_style_context().add_provider(css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

        def label(name, container=body):
            element = Gtk.Label(xalign=0)
            element.set_name(name)
            element.set_line_wrap(True)
            element.set_line_wrap_mode(2)
            element.set_max_width_chars(46)
            element.set_selectable(True)
            element.set_can_focus(False)
            element.get_style_context().add_provider(css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
            container.pack_start(element, False, False, 0)
            return element

        header = Gtk.HeaderBar()
        header.set_name("card-header")
        header.set_has_subtitle(False)
        header.set_custom_title(Gtk.Box())
        header.get_style_context().add_provider(css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        mark = icon(30)
        header.pack_start(Gtk.Image.new_from_pixbuf(mark))
        brand = Gtk.Label(label=APP_NAME, name="brand")
        brand.get_style_context().add_provider(css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        header.pack_start(brand)
        self.close_card = Gtk.Button.new_from_icon_name("window-close-symbolic", Gtk.IconSize.MENU)
        self.close_card.set_name("card-close")
        self.close_card.get_style_context().add_provider(css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.close_card.connect("clicked", lambda *_: window.close())
        header.pack_end(self.close_card)
        window.set_titlebar(header)
        header.show_all()

        self.heading = label("title")
        self.author = label("artist")
        self.caption = label("caption")
        self.provenance = Gtk.Expander()
        source_title = Gtk.Label(name="source-title")
        source_title.get_style_context().add_provider(css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.provenance.set_label_widget(source_title)
        self.provenance.get_style_context().add_provider(css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        body.pack_start(self.provenance, False, False, 0)
        details = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin_top=12)
        self.provenance.add(details)
        self.credit = label("credit", details)
        links = Gtk.Box(spacing=10)
        details.pack_start(links, False, False, 0)
        self.source, self.terms = Gtk.LinkButton(), Gtk.LinkButton()
        for link in (self.source, self.terms):
            links.pack_start(link, False, False, 0)
        self.fill_info()
        for link in (self.source, self.terms):
            link.get_child().get_style_context().add_provider(css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

        def place(monitor):
            if self.info is not window or self.closing:
                return
            area = monitor.get_workarea()
            limit = min(755, int(area.height * 0.8))
            scroll.set_max_content_height(limit)

            def fit():
                if self.info is window and not self.closing:
                    width = window.get_size().width
                    height = body.get_preferred_height_for_width(width).natural_height
                    window.resize(width, min(height, limit))
                    scroll.get_vadjustment().set_value(0)
                return False

            self.fit_info = fit
            self.provenance.connect("notify::expanded", lambda *_: GLib.idle_add(fit))
            prepare_card(window)
            window.show_all()
            fit()
            window.set_focus(self.provenance)
            center_card(window, monitor)

            def settle():
                if self.info is window and not self.closing:
                    center_card(window, monitor)
                    actual = self.card_display.get_monitor_at_window(window.get_window())
                    logging.info("Image card target=%s actual=%s", monitor.get_model(), actual.get_model())
                return False

            GLib.timeout_add(130, settle)

        target_monitor(self.card_display, self.model.library.preference("follow_pointer") == "1", place)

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
            self.start_shortcut()

        def check():
            if session.take_activation():
                self.show_window()
            return not self.closing

        GLib.timeout_add(500, check)

    def unbind(self):
        if self.shortcut:
            self.shortcut.stop()
        self.model.library.set_preference("portal_shortcut", "0")

    def start_shortcut(self, key=None):
        from .portal import PortalShortcut

        if self.shortcut is None:
            try:
                bus = Gio.bus_get_sync(Gio.BusType.SESSION) if is_snap() else register_shortcut_bus(self.directory)
            except (OSError, GLib.Error):
                logging.warning("Could not register the gallery shortcut", exc_info=True)
                self.send("shortcut", trigger="", pending=False)
                return
            self.shortcut = PortalShortcut(bus, self.shortcut_activated, self.shortcut_changed)
        self.shortcut.start(self.strings["tray_about"])

    def shortcut_activated(self):
        logging.info("Global shortcut, hidden=%s, opening=%s", not self.window.get_visible(), not self.info)
        self.toggle_info()

    def shortcut_changed(self):
        from .portal import trigger_label

        trigger = self.shortcut.trigger
        if trigger and self.model.library.preference("portal_shortcut") != "1":
            self.model.library.set_preference("portal_shortcut", "1")
        self.send("shortcut", trigger=trigger_label(trigger), pending=self.shortcut.pending)
        logging.info("Desktop shortcut active=%s pending=%s", bool(trigger), self.shortcut.pending)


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
    from ...desktop import enable_first_login, new_install

    parser = argparse.ArgumentParser(description=TITLE)
    parser.add_argument("--data-dir", type=Path, default=data_directory() if is_snap() else None, required=not is_snap())
    parser.add_argument("--shortcut", action="store_true")
    parser.add_argument("--startup", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    GLib.set_prgname("atlas-of-images")
    GLib.set_application_name(TITLE)
    Gdk.set_program_class(APP_NAME)
    set_process_name()
    session = SnapSession.register(args.data_dir, args.startup)
    if session is None:
        return
    fresh = new_install(args.data_dir, args.startup)
    if fresh and is_snap():
        try:
            enable_first_login(args.data_dir, ubuntu_session=session)
        except OSError:
            logging.warning("Could not enable sign-in launch", exc_info=True)
    client = Client(args.data_dir)
    client.attach(session, args.shortcut or is_snap())
    if args.startup:
        def ensure_access():
            if not client.tray.ready.is_set():
                client.show_window()
            return False
        GLib.timeout_add(3500, ensure_access)
    else:
        client.show_window()
    GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGTERM, client.quit)
    Gtk.main()


if __name__ == "__main__":
    main()
