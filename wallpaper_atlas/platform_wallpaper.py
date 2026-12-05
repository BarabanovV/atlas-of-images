import ctypes
import os
from pathlib import Path
from uuid import UUID


def set_wallpaper(path: Path):
    if os.name != "nt":
        raise NotImplementedError("Wallpaper integration is awaiting testing on Ubuntu GNOME.")

    ole32 = ctypes.OleDLL("ole32")
    ole32.CoInitializeEx(None, 2)
    instance = ctypes.c_void_p()
    try:
        clsid = (ctypes.c_ubyte * 16).from_buffer_copy(
            UUID("c2cf3110-460e-4fc1-b9d0-8a1c0c9cc4bd").bytes_le)
        iid = (ctypes.c_ubyte * 16).from_buffer_copy(
            UUID("b92b56a9-8b55-4e14-9a89-0199bbb6f93b").bytes_le)
        ole32.CoCreateInstance(clsid, None, 4, iid, ctypes.byref(instance))
        vtable = ctypes.cast(instance, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        try:
            position = ctypes.WINFUNCTYPE(ctypes.HRESULT, ctypes.c_void_p, ctypes.c_int)(vtable[10])
            wallpaper = ctypes.WINFUNCTYPE(
                ctypes.HRESULT, ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_wchar_p
            )(vtable[3])
            if position(instance, 4) < 0:  # DWPOS_FILL
                raise OSError("Windows could not set the wallpaper position.")
            if wallpaper(instance, None, str(path.resolve())) < 0:
                raise OSError("Windows could not set the wallpaper.")
        finally:
            ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(vtable[2])(instance)
    finally:
        ole32.CoUninitialize()
