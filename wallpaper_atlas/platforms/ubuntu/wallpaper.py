"""Wallpaper integration for Ubuntu's GNOME desktop."""

from hashlib import file_digest
import logging
import os
from pathlib import Path
import re
from shutil import copyfile
import subprocess
from tempfile import NamedTemporaryFile

from PIL import Image

from ...composition import DEFAULT_STYLE, save_wallpaper
from .monitors import displays, render


SCHEMA = "org.gnome.desktop.background"


def gsettings(*args: str) -> str:
    try:
        return subprocess.run(
            ["gsettings", *args], check=True, capture_output=True, text=True, timeout=5,
        ).stdout.strip()
    except (subprocess.SubprocessError, OSError) as error:
        raise OSError("Could not update the GNOME background. Run Atlas in your GNOME session.") from error


def is_gnome():
    return "gnome" in os.environ.get("XDG_CURRENT_DESKTOP", "").casefold().split(":")


def set_wallpaper(path: Path, style: str = DEFAULT_STYLE):
    if not is_gnome():
        raise NotImplementedError("On Linux, a GNOME desktop session is required.")

    previous = {key: gsettings("get", SCHEMA, key)
                for key in ("picture-options", "picture-uri", "picture-uri-dark")}
    for key in previous:
        if gsettings("writable", SCHEMA, key) != "true":
            raise OSError(f"The GNOME background setting {key} is locked.")

    try:
        from gi.repository import GLib
        try:
            screens = displays()
        except (GLib.Error, KeyError, ValueError):
            logging.warning("Cannot read Mutter display modes", exc_info=True)
            screens = []
    except ImportError:
        screens = []

    placement = "scaled"
    if screens:
        folder = path.parent.parent / "desktop"
        folder.mkdir(exist_ok=True)
        active = {previous[key].strip("'") for key in ("picture-uri", "picture-uri-dark")}
        with Image.open(path) as image:
            with NamedTemporaryFile(dir=folder, delete=False) as temp:
                staging = Path(temp.name)
            try:
                if image.format == "JPEG" and all(image.width * h == image.height * w
                                                  for *_, w, h in screens):
                    copyfile(path, staging)
                else:
                    canvas, placement = render(image, screens, style)
                    save_wallpaper(canvas, staging)
                # GNOME can keep a texture cached by URI across rapid changes.
                with staging.open("rb") as rendered:
                    digest = file_digest(rendered, "sha256").hexdigest()
                slots = (folder / f"gnome-{digest}-{n}.jpg" for n in range(3))
                output = next(item for item in slots if item.resolve().as_uri() not in active)
                staging.replace(output)
            finally:
                staging.unlink(missing_ok=True)
        path = output

    uri = path.resolve().as_uri()
    values = {"picture-options": placement, "picture-uri": uri, "picture-uri-dark": uri}
    changed = []
    try:
        for key, value in values.items():
            gsettings("set", SCHEMA, key, value)
            changed.append(key)
            if gsettings("get", SCHEMA, key).strip("'") != value:
                raise OSError(f"GNOME did not persist {key}.")
    except OSError:
        restored = True
        for key in reversed(changed):
            try:
                gsettings("set", SCHEMA, key, previous[key])
            except OSError:
                restored = False
        if screens and restored:
            output.unlink(missing_ok=True)
        raise

    if screens:
        for old in folder.glob("gnome-*.jpg"):
            if not re.fullmatch(r"gnome-(?:[0-9a-f]{64}-)?[0-2]\.jpg", old.name):
                continue
            if old != output and old.resolve().as_uri() not in active:
                try:
                    old.unlink(missing_ok=True)
                except OSError:
                    logging.warning("Could not remove an old Atlas wallpaper", exc_info=True)
