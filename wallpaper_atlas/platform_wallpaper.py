from contextlib import contextmanager
import ctypes
import os
from pathlib import Path
import tempfile
from uuid import UUID

from PIL import Image, ImageOps

from .composition import frame_painting


@contextmanager
def desktop_wallpaper():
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

        def call(index, result_type, parameter_types, *args):
            method = ctypes.WINFUNCTYPE(result_type, ctypes.c_void_p, *parameter_types)(vtable[index])
            result = method(instance, *args)
            if result_type is ctypes.HRESULT and result < 0:
                raise OSError(f"Windows wallpaper API returned 0x{result & 0xffffffff:08x}.")
            return result

        try:
            yield call
        finally:
            call(2, ctypes.c_ulong, ())
    finally:
        ole32.CoUninitialize()


def monitors(call):
    from ctypes.wintypes import RECT

    count = ctypes.c_uint()
    call(6, ctypes.HRESULT, (ctypes.POINTER(ctypes.c_uint),), ctypes.byref(count))
    for index in range(count.value):
        device = ctypes.c_void_p()
        call(5, ctypes.HRESULT, (ctypes.c_uint, ctypes.POINTER(ctypes.c_void_p)),
             index, ctypes.byref(device))
        try:
            device_id = ctypes.wstring_at(device)
            rect = RECT()
            call(7, ctypes.HRESULT, (ctypes.c_wchar_p, ctypes.POINTER(RECT)), device_id, ctypes.byref(rect))
            yield device_id, (rect.right - rect.left, rect.bottom - rect.top)
        finally:
            ctypes.windll.ole32.CoTaskMemFree(device)


def display_sizes() -> list[tuple[int, int]]:
    with desktop_wallpaper() as call:
        return [size for _, size in monitors(call) if min(size) > 0]


def set_wallpaper(path: Path, *, preserve_painting: bool = False):
    with desktop_wallpaper() as call:
        if not preserve_painting:
            call(10, ctypes.HRESULT, (ctypes.c_int,), 4)  # DWPOS_FILL
            call(3, ctypes.HRESULT, (ctypes.c_wchar_p, ctypes.c_wchar_p), None, str(path.resolve()))
            return

        targets = [(device, size) for device, size in monitors(call) if min(size) > 0]
        if not targets:
            raise OSError("Windows reported no active monitors.")
        rendered_dir = path.parent.parent / "desktop"
        rendered_dir.mkdir(exist_ok=True)
        # Alternate slots so Explorer receives a new path and keeps the previous
        # render available until this application succeeds.
        marker = rendered_dir / "active-slot"
        slot = 1 if marker.exists() and marker.read_text(encoding="ascii") == "0" else 0
        rendered = {}
        with Image.open(path) as image:
            for size in dict.fromkeys(size for _, size in targets):
                name = f"wallpaper-{slot}-{size[0]}x{size[1]}.jpg"
                output = rendered_dir / name
                with tempfile.NamedTemporaryFile(dir=rendered_dir, delete=False) as file:
                    staging = Path(file.name)
                try:
                    frame_painting(image, size).save(staging, format="JPEG", quality=94)
                    staging.replace(output)
                finally:
                    staging.unlink(missing_ok=True)
                rendered[size] = output

        call(10, ctypes.HRESULT, (ctypes.c_int,), 4)  # The canvas already matches each monitor.
        for device, size in targets:
            call(3, ctypes.HRESULT, (ctypes.c_wchar_p, ctypes.c_wchar_p),
                 device, str(rendered[size].resolve()))
        marker.write_text(str(slot), encoding="ascii")
        for old in rendered_dir.glob(f"wallpaper-{slot}-*.jpg"):
            if old not in rendered.values():
                old.unlink(missing_ok=True)
