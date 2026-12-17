"""GNOME application identity and monitor placement for the source gallery."""

import os
from pathlib import Path
import sys

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, Gio, GLib, Gtk

from .startup import quote

APP_ID = "io.github.BarabanovV.AtlasGalleryDev"


def register_shortcut_bus(directory):
    """The host registry requires a matching desktop ID before the first portal call."""
    from .portal import SERVICE, PATH

    folder = Path(GLib.get_user_data_dir()) / "applications"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{APP_ID}.desktop"
    source = Path(__file__).resolve().parents[3]
    argv = [sys.executable, "-m", "wallpaper_atlas.platforms.ubuntu.gallery",
            "--data-dir", str(directory.resolve()), "--shortcut"]
    entry = ("[Desktop Entry]\nType=Application\nName=Atlas of Images (0.4.0 dev)\n"
             f"Path={source}\nExec={' '.join(map(quote, argv))}\n"
             f"Icon={source / 'wallpaper_atlas/assets/atlas-icon.png'}\n"
             "NoDisplay=true\nTerminal=false\n")
    if not path.exists():
        with path.open("x", encoding="utf-8") as file:
            file.write(entry)
    elif path.read_text(encoding="utf-8") != entry:
        raise OSError("A different development launcher owns the gallery desktop ID")
    flags = Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT | Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION
    address = Gio.dbus_address_get_for_bus_sync(Gio.BusType.SESSION, None)
    bus = Gio.DBusConnection.new_for_address_sync(address, flags, None, None)
    try:
        bus.call_sync(SERVICE, PATH, "org.freedesktop.host.portal.Registry", "Register",
                      GLib.Variant("(sa{sv})", (APP_ID, {})), None, Gio.DBusCallFlags.NONE, 2500, None)
    except GLib.Error:
        bus.close_sync(None)
        raise
    return bus


def card_display():
    # Keep the main window on native Wayland. Only XWayland permits explicit
    # placement on the monitor identified by the compositor.
    display = Gdk.Display.get_default()
    if os.environ.get("WAYLAND_DISPLAY") and os.environ.get("DISPLAY"):
        return Gdk.Display.open(os.environ["DISPLAY"]) or display
    return display


def target_monitor(display, follow, callback):
    primary = display.get_primary_monitor() or display.get_monitor(0)
    if not follow or display.get_n_monitors() == 1:
        callback(primary)
        return
    if not os.environ.get("WAYLAND_DISPLAY"):
        _, x, y = display.get_default_seat().get_pointer().get_position()
        callback(display.get_monitor_at_point(x, y) or primary)
        return

    # As in monitors.compositor_position, let Mutter place an invisible splash.
    # XWayland pointer coordinates can be stale over other Wayland clients.
    probe = Gtk.Window()
    probe.set_screen(display.get_default_screen())
    probe.set_type_hint(Gdk.WindowTypeHint.SPLASHSCREEN)
    probe.set_decorated(False)
    probe.set_accept_focus(False)
    probe.set_skip_taskbar_hint(True)
    probe.set_opacity(0)
    probe.set_default_size(16, 16)

    def finish():
        monitor = display.get_monitor_at_window(probe.get_window()) or primary
        probe.destroy()
        callback(monitor)
        return False

    probe.show()
    GLib.timeout_add(125, finish)


def center_card(window, monitor):
    area = monitor.get_workarea()
    width, height = window.get_size()
    window.move(area.x + (area.width - width) // 2, area.y + (area.height - height) // 2)
