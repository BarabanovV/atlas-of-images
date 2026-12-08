from contextlib import contextmanager
import ctypes
from hashlib import sha256
from pathlib import Path

from .startup import is_packaged


def enable_dpi() -> int:
    user = ctypes.windll.user32
    # Use physical coordinates even when the executable has a system-DPI manifest.
    user.SetThreadDpiAwarenessContext.restype = ctypes.c_void_p
    if not user.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4)):  # PER_MONITOR_AWARE_V2
        user.SetProcessDPIAware()
    return user.GetDpiForSystem()


def set_app_identity():
    if not is_packaged():
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            ctypes.c_wchar_p("WallpaperAtlas.Desktop"))


@contextmanager
def single_instance(directory: Path):
    name = "Local\\WallpaperAtlas-" + sha256(str(directory).casefold().encode()).hexdigest()[:20]
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateMutexW.argtypes = (ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p)
    kernel.CreateMutexW.restype = ctypes.c_void_p
    kernel.CloseHandle.argtypes = (ctypes.c_void_p,)
    mutex = kernel.CreateMutexW(None, False, name)
    if not mutex:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        yield ctypes.get_last_error() != 183
    finally:
        kernel.CloseHandle(mutex)
