"""Read physical modes and logical placement from Mutter, including fractional scaling."""

from math import sqrt
import os
import re
import subprocess

from PIL import Image

from ...composition import DEFAULT_STYLE, compose_wallpaper
from .startup import is_snap


def displays():
    if is_snap():
        # The desktop plug permits RandR but not Mutter's DisplayConfig API.
        return [(x, y, w, h, w, h) for x, y, w, h, _ in randr_monitors()]

    from gi.repository import Gio

    bus = Gio.bus_get_sync(Gio.BusType.SESSION)
    name = "org.gnome.Mutter.DisplayConfig"
    state = bus.call_sync(name, "/org/gnome/Mutter/DisplayConfig", name, "GetCurrentState",
                          None, None, Gio.DBusCallFlags.NONE, 3000, None)
    _, monitors, logical, properties = state.unpack()
    modes = {spec[0]: (mode[1], mode[2]) for spec, available, _ in monitors
             for mode in available if mode[-1].get("is-current")}
    result = []
    for x, y, scale, rotation, _, members, _ in logical:
        width, height = max((modes[item[0]] for item in members), key=lambda size: size[0] * size[1])
        if rotation % 2:
            width, height = height, width
        factor = scale if properties.get("layout-mode", 1) == 1 else 1
        result.append((x, y, round(width / factor), round(height / factor), width, height))
    return result


def randr_monitors():
    try:
        result = subprocess.run(["xrandr", "--listactivemonitors"], capture_output=True,
                                text=True, check=True, timeout=2)
    except (OSError, subprocess.SubprocessError):
        return
    for line in result.stdout.splitlines():
        fields = line.split()
        if len(fields) < 3:
            continue
        match = re.fullmatch(r"(\d+)(?:/\d+)?x(\d+)(?:/\d+)?([+-]\d+)([+-]\d+)", fields[2])
        if not match:
            continue
        width, height, x, y = map(int, match.groups())
        if width <= 0 or height <= 0:
            continue
        yield x, y, width, height, "*" in fields[1]


def window_monitor(root, follow_pointer, screens=None):
    if screens is None:
        screens = list(randr_monitors())
    point = None
    if follow_pointer and len(screens) > 1:
        if (os.environ.get("XDG_SESSION_TYPE") == "wayland"
                and "GNOME" in os.environ.get("XDG_CURRENT_DESKTOP", "").split(":")):
            point = compositor_position(root)
        if point is None:
            point = root.winfo_pointerxy()
    return primary_monitor(root.winfo_screenwidth(), root.winfo_screenheight(), point, screens)


def compositor_position(root):
    """Ask Mutter to place a transparent splash on the current output.

    XWayland's pointer can be stale over native Wayland surfaces. Mutter can
    report a temporary work-area origin before centering the splash.
    """
    import tkinter as tk

    probe = tk.Toplevel(root)
    probe.withdraw()
    ready = tk.BooleanVar(root)
    position = None
    settle = None

    def placed(event):
        nonlocal position, settle
        if event.widget == probe and (event.x or event.y):
            position = event.x + event.width // 2, event.y + event.height // 2
            if settle is not None:
                root.after_cancel(settle)
            settle = root.after(50, ready.set, True)

    timeout = root.after(200, ready.set, True)
    try:
        probe.attributes("-type", "splash", "-alpha", 0.0)
        probe.focusmodel("active")
        probe.geometry("16x16")
        probe.bind("<Configure>", placed)
        probe.deiconify()
        if not ready.get():
            root.wait_variable(ready)
        return position
    finally:
        root.after_cancel(timeout)
        if settle is not None:
            root.after_cancel(settle)
        probe.destroy()


def primary_monitor(screen_width, screen_height, pointer=None, screens=None):
    """Tk on XWayland uses RandR pixels, not Mutter's logical dimensions."""
    first = primary = None
    for x, y, width, height, is_primary in (randr_monitors() if screens is None else screens):
        if pointer and x <= pointer[0] < x + width and y <= pointer[1] < y + height:
            return x, y, width, height
        if is_primary:
            primary = x, y, width, height
        if first is None:
            first = x, y, width, height
    return primary or first or (0, 0, screen_width, screen_height)


def window_geometry(monitor):
    x, y, width, height = monitor
    w, h = round(width * 0.75), round(height * 0.75)
    return w, h, x + (width - w) // 2, y + (height - h) // 2


def render(image, screens, style=DEFAULT_STYLE):
    if not screens:
        raise ValueError("No active screens")
    largest = max(screens, key=lambda s: s[4] * s[5])
    if all(s[4] * largest[5] == s[5] * largest[4] for s in screens):
        width, height = largest[4:]
        if is_snap():
            # Fractional scaling can inflate XWayland pixels beyond the physical panel.
            scale = min(1, sqrt(3840 * 2160 / (width * height)))
            width, height = max(1, round(width * scale)), max(1, round(height * scale))
        return compose_wallpaper(image, (width, height), style), "scaled"

    left = min(s[0] for s in screens)
    top = min(s[1] for s in screens)
    width = max(x + w for x, _, w, *_ in screens) - left
    height = max(y + h for _, y, _, h, *_ in screens) - top
    # Limit the combined canvas on sparse layouts and high-DPI displays.
    scale = min(max(s[4] / s[2] for s in screens), sqrt(32_000_000 / (width * height)),
                16384 / max(width, height))
    canvas = Image.new("RGB", (round(width * scale), round(height * scale)))
    for x, y, w, h, *_ in screens:
        x, y = x - left, y - top
        origin = round(x * scale), round(y * scale)
        size = round((x + w) * scale) - origin[0], round((y + h) * scale) - origin[1]
        canvas.paste(compose_wallpaper(image, size, style), origin)
    return canvas, "spanned"
