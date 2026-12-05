"""Wallpaper integration for Ubuntu's GNOME desktop."""

import os
from pathlib import Path
import subprocess


SCHEMA = "org.gnome.desktop.background"


def gsettings(*args: str) -> str:
    try:
        return subprocess.run(
            ["gsettings", *args], check=True, capture_output=True, text=True, timeout=5,
        ).stdout.strip()
    except (subprocess.SubprocessError, OSError) as error:
        raise OSError("Could not update the GNOME background. Run Atlas in your GNOME session.") from error


def set_wallpaper(path: Path):
    desktops = os.environ.get("XDG_CURRENT_DESKTOP", "").casefold().split(":")
    if "gnome" not in desktops:
        raise NotImplementedError("On Linux, Wallpaper Atlas requires a GNOME desktop session.")

    values = {
        "picture-options": "scaled",
        "picture-uri": path.resolve().as_uri(),
        "picture-uri-dark": path.resolve().as_uri(),
    }
    previous = {key: gsettings("get", SCHEMA, key) for key in values}
    for key in values:
        if gsettings("writable", SCHEMA, key) != "true":
            raise OSError(f"The GNOME background setting {key} is locked.")

    changed = []
    try:
        for key, value in values.items():
            gsettings("set", SCHEMA, key, value)
            changed.append(key)
    except OSError:
        for key in reversed(changed):
            try:
                gsettings("set", SCHEMA, key, previous[key])
            except OSError:
                pass
        raise
