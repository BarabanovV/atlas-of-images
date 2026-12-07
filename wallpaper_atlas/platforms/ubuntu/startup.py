"""Per-profile XDG autostart for the installed Python environment."""

from hashlib import sha256
import os
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile


def profile_id(directory):
    return sha256(os.fsencode(directory.resolve())).hexdigest()[:20]


def is_snap():
    return os.environ.get("ATLAS_SNAP") == "1" and os.environ.get("SNAP_NAME") == "atlas-of-images"


def entry_path(directory):
    if is_snap():
        return Path(os.environ["SNAP_USER_DATA"]) / ".config/autostart/atlas-of-images.desktop"
    config = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return config / "autostart" / f"atlas-of-images-{profile_id(directory)}.desktop"


def quote(argument):
    if any(char in argument for char in "\n\r"):
        raise OSError("Invalid desktop entry argument")
    escaped = "".join("\\" + c if c in '\\"$`' else c for c in argument)
    return '"' + escaped.replace("\\", "\\\\").replace("%", "%%") + '"'


def startup_enabled(directory):
    path = entry_path(directory)
    try:
        lines = path.read_text(encoding="utf8").lower().splitlines()
    except (OSError, UnicodeError):
        return False
    return "hidden=true" not in lines and "x-gnome-autostart-enabled=false" not in lines


def set_startup(directory, enabled):
    path = entry_path(directory)
    if not enabled:
        path.unlink(missing_ok=True)
        return
    args = [sys.executable, "-m", "wallpaper_atlas", "--data-dir", str(directory.resolve()), "gui", "--startup"]
    command = "atlas-of-images --startup" if is_snap() else " ".join(map(quote, args))
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        staging = Path(tmp.name)
    try:
        staging.write_text("[Desktop Entry]\nType=Application\nName=Atlas of Images\n"
                           f"Exec={command}\nTerminal=false\nOnlyShowIn=GNOME;\n", encoding="utf8")
        staging.replace(path)
    finally:
        staging.unlink(missing_ok=True)
