"""Match Tk's XWayland text to the current GNOME desktop."""

import os
from tkinter import font


def font_factor(tk_width, logical_width, tk_text, logical_text):
    if min(tk_width, logical_width, tk_text, logical_text) <= 0:
        return 1.0
    ratio = tk_width / logical_width * logical_text / tk_text
    # Small differences between Pango and Tk are normal font hinting.
    return 1.0 if 0.9 <= ratio <= 1.1 else min(4.0, max(0.5, ratio))


def display_scales(root, family, screens):
    desktops = os.environ.get("XDG_CURRENT_DESKTOP", "").split(":")
    if not screens or os.environ.get("XDG_SESSION_TYPE") != "wayland" or "GNOME" not in desktops:
        return 1.0, 1.0
    try:
        import gi

        gi.require_version("Gtk", "3.0")
        gi.require_version("Gdk", "3.0")
        from gi.repository import Gdk, Gtk, Pango
    except (ImportError, ValueError):
        return 1.0, 1.0

    display = Gdk.Display.get_default()
    if not display or not display.get_n_monitors():
        return 1.0, 1.0
    # XWayland uses one coordinate scale across outputs, including mixed DPI.
    rects = [display.get_monitor(i).get_geometry() for i in range(display.get_n_monitors())]
    logical_width = max(r.x + r.width for r in rects) - min(r.x for r in rects)
    sample = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    layout = Gtk.Label().create_pango_layout(sample)
    layout.set_font_description(Pango.FontDescription(f"{family} 11"))
    measured = font.Font(root=root, family=family, size=11).measure(sample)
    # Tk caches the desktop width at startup, before GNOME can restore scaling.
    width = max(s[0] + s[2] for s in screens) - min(s[0] for s in screens)
    canvas = max(1, width / logical_width) if logical_width > 0 else 1
    return canvas, font_factor(width, logical_width, measured, layout.get_pixel_size()[0])
