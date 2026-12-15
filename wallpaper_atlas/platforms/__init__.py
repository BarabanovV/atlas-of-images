"""Operating-system integration for Atlas of Images."""

import sys
from pathlib import Path

from ..composition import DEFAULT_STYLE


def set_wallpaper(path: Path, style: str = DEFAULT_STYLE):
    if sys.platform == "win32":
        from .windows.wallpaper import set_wallpaper as apply
    elif sys.platform == "linux":
        from .ubuntu import set_wallpaper as apply
    else:
        raise NotImplementedError("Wallpaper integration is unavailable on this operating system.")
    apply(path, style)
