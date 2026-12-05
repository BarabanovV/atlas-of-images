"""Operating-system integration for Wallpaper Atlas."""

import sys
from pathlib import Path


def set_wallpaper(path: Path):
    if sys.platform == "win32":
        from .windows.wallpaper import set_wallpaper as apply
    elif sys.platform == "linux":
        from .ubuntu import set_wallpaper as apply
    else:
        raise NotImplementedError("Wallpaper integration is unavailable on this operating system.")
    apply(path)
