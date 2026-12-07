"""One foreground or background instance per profile."""

import fcntl
import logging
import os

from gi.repository import Gio, GLib

from .startup import is_snap, profile_id


class SnapSession:
    """Hold a per-profile lock and coalesce requests to reopen the window."""

    @classmethod
    def register(cls, directory, startup):
        directory.mkdir(parents=True, exist_ok=True)
        lock = (directory / "session.lock").open("a+b", buffering=0)
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            with lock:
                if not startup:
                    lock.write(b"1")
            return None
        return cls(lock)

    def __init__(self, lock):
        self.lock = lock

    def take_activation(self):
        if os.fstat(self.lock.fileno()).st_size:
            self.lock.truncate(0)
            return True
        return False


def register(directory, startup):
    if is_snap():
        return SnapSession.register(directory, startup)
    app = Gio.Application(application_id="io.github.BarabanovV.Atlas.p" + profile_id(directory))
    try:
        app.register(None)
    except GLib.Error as error:
        raise OSError("Cannot register on the GNOME session bus") from error
    if app.get_is_remote():
        if not startup:
            app.activate()
            app.get_dbus_connection().flush_sync(None)
        return None
    return app


def attach(app, desktop, startup):
    desktop.ubuntu_session = app

    def invoke(callback):
        if desktop.root.grab_current() is None:
            callback()

    if isinstance(app, SnapSession):
        def check_activation():
            desktop.root.after(250, check_activation)
            if app.take_activation():
                invoke(desktop.show_window)

        check_activation()
        from .portal import ShortcutSettings
        desktop.portal_shortcut = ShortcutSettings(desktop, lambda: invoke(desktop.toggle_wallpaper_info))
    else:
        app.connect("activate", lambda *_: invoke(desktop.show_window))
        action = Gio.SimpleAction.new("about-image", None)
        action.connect("activate", lambda *_: invoke(desktop.toggle_wallpaper_info))
        app.add_action(action)
        try:
            from .hotkey import WallpaperHotkey
            desktop.wallpaper_hotkey = WallpaperHotkey(desktop.directory, app.get_application_id())
        except (ImportError, ValueError, OSError, GLib.Error):
            logging.warning("GNOME shortcuts unavailable", exc_info=True)

    context = GLib.MainContext.default()

    def dispatch():
        desktop.root.after(50, dispatch)
        for _ in range(32):
            if not context.iteration(False):
                break

    desktop.root.after(0, dispatch)
    try:
        from .tray import UbuntuTray
        desktop.tray = UbuntuTray(desktop)
    except (ImportError, ValueError, OSError, GLib.Error):
        logging.warning("Ubuntu indicator unavailable", exc_info=True)

    def ensure_access():
        if desktop.tray is None or not desktop.tray.ready.is_set():
            desktop.show_window()

    if startup:
        desktop.root.after(3500, ensure_access)
