from contextlib import ExitStack, contextmanager
import ctypes
import os
from pathlib import Path
import sys
import tempfile
import time
from threading import Lock
from uuid import UUID

from PIL import Image

from ...composition import DEFAULT_STYLE, compose_wallpaper, save_wallpaper
from .startup import is_packaged


@contextmanager
def desktop_wallpaper():
    if os.name != "nt":
        raise NotImplementedError("This wallpaper backend requires Windows.")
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


def _monitor_size(call, device_id):
    from ctypes.wintypes import RECT

    rect = RECT()
    result = call(7, ctypes.HRESULT, (ctypes.c_wchar_p, ctypes.POINTER(RECT)), device_id, ctypes.byref(rect))
    if result == 1:  # S_FALSE: a remembered, detached display.
        return None
    return rect.right - rect.left, rect.bottom - rect.top


def _active_monitor_count():
    return ctypes.windll.user32.GetSystemMetrics(80)  # SM_CMONITORS


def monitors(call):
    count = ctypes.c_uint()
    call(6, ctypes.HRESULT, (ctypes.POINTER(ctypes.c_uint),), ctypes.byref(count))
    found = 0
    failure = None
    for index in range(count.value):
        device = ctypes.c_void_p()
        call(5, ctypes.HRESULT, (ctypes.c_uint, ctypes.POINTER(ctypes.c_void_p)),
             index, ctypes.byref(device))
        try:
            device_id = ctypes.wstring_at(device)
            try:
                size = _monitor_size(call, device_id)
            except OSError as error:
                # Windows 11 can return E_FAIL instead of S_FALSE for a disabled output.
                if getattr(error, "winerror", None) != -2147467259:
                    raise
                failure = error
                continue
            if size and min(size) > 0:
                found += 1
                yield device_id, size
        finally:
            ctypes.windll.ole32.CoTaskMemFree(device)
    if failure and (not found or found != _active_monitor_count()):
        raise failure


def display_sizes() -> list[tuple[int, int]]:
    with desktop_wallpaper() as call:
        return [size for _, size in monitors(call) if min(size) > 0]


def _sync_virtual_desktops(path: str):
    # Private Explorer ABI. Only use the tested build and exact interface IID.
    # MScholtes/VirtualDesktop, VirtualDesktop11-24H2.cs, slot 18 incl. IUnknown.
    if sys.getwindowsversion().build != 26300:
        return

    pointer = ctypes.c_void_p

    def guid(value):
        return (ctypes.c_ubyte * 16).from_buffer_copy(UUID(value).bytes_le)

    def method(instance, index, result, *types):
        table = ctypes.cast(instance, ctypes.POINTER(ctypes.POINTER(pointer))).contents
        return ctypes.WINFUNCTYPE(result, pointer, *types)(table[index])

    try:
        with ExitStack() as cleanup:
            shell = pointer()
            ctypes.OleDLL("ole32").CoCreateInstance(
                guid("C2F03A33-21F5-47FA-B4BB-156362A2F239"), None, 4,
                guid("6D5140C1-7436-11CE-8034-00AA006009FA"), ctypes.byref(shell))
            cleanup.callback(method(shell, 2, ctypes.c_ulong), shell)
            manager = pointer()
            query_service = method(shell, 3, ctypes.HRESULT, pointer, pointer, ctypes.POINTER(pointer))
            status = query_service(
                shell, guid("C5E0CDCA-7B6E-41B2-9FC4-D93975CC467B"),
                guid("53F5CA0B-158F-4124-900C-057158060B27"), ctypes.byref(manager))
            if status < 0 or not manager:
                return
            cleanup.callback(method(manager, 2, ctypes.c_ulong), manager)
            combase = ctypes.OleDLL("combase")
            handle = pointer()
            units = len(path.encode("utf-16-le")) // 2
            combase.WindowsCreateString(ctypes.c_wchar_p(path), units, ctypes.byref(handle))
            cleanup.callback(combase.WindowsDeleteString, handle)
            update = method(manager, 18, ctypes.HRESULT, pointer)
            update(manager, handle)
    except (OSError, AttributeError):
        # The normal monitor assignment already succeeded, even if Explorer restarted.
        return


class _LayoutChanged(OSError):
    pass


def _targets(call):
    targets = dict(monitors(call))
    if not targets or len(targets) != _active_monitor_count():
        raise _LayoutChanged("Windows is reconfiguring active monitors.")
    return targets


_assignment = Lock()


def set_wallpaper(path: Path, style: str = DEFAULT_STYLE):
    with _assignment:
        _set_wallpaper(path, style)


def _set_wallpaper(path: Path, style: str):
    # Reopen COM on each attempt. Keep the same artwork and history entry.
    for delay in (0.25, 0.75, 1.5, None):
        try:
            return _apply_once(path, style)
        except OSError as error:
            if delay is None or not (
                isinstance(error, _LayoutChanged)
                or getattr(error, "winerror", None) == -2147467259  # E_FAIL
            ):
                raise
            time.sleep(delay)


def _apply_once(path: Path, style: str):
    with desktop_wallpaper() as call:
        targets = _targets(call)
        rendered_dir = path.parent.parent / "desktop"
        rendered_dir.mkdir(exist_ok=True)
        # Alternate slots so Explorer receives a new path and keeps the previous
        # render available until this application succeeds.
        marker = rendered_dir / "active-slot"
        slot = 1 if marker.exists() and marker.read_text(encoding="ascii") == "0" else 0
        rendered = {}
        with Image.open(path) as image:
            for size in dict.fromkeys(targets.values()):
                name = f"wallpaper-{slot}-{size[0]}x{size[1]}.jpg"
                output = rendered_dir / name
                with tempfile.NamedTemporaryFile(dir=rendered_dir, delete=False) as file:
                    staging = Path(file.name)
                try:
                    save_wallpaper(compose_wallpaper(image, size, style), staging)
                    staging.replace(output)
                finally:
                    staging.unlink(missing_ok=True)
                rendered[size] = output

        if _targets(call) != targets:
            raise _LayoutChanged("Monitor layout changed during rendering.")
        call(10, ctypes.HRESULT, (ctypes.c_int,), 4)  # The canvas already matches each monitor.
        for device, size in targets.items():
            call(3, ctypes.HRESULT, (ctypes.c_wchar_p, ctypes.c_wchar_p),
                 device, str(rendered[size].resolve()))
        # Explorer accepts one shared path. Only share a canvas when it fits
        # every monitor without cropping. Store builds never use this private API.
        width, height = max(rendered)
        if not is_packaged() and all(w * height == h * width for w, h in rendered):
            _sync_virtual_desktops(str(rendered[width, height].resolve()))
        marker.write_text(str(slot), encoding="ascii")
        for old in rendered_dir.glob(f"wallpaper-{slot}-*.jpg"):
            if old not in rendered.values():
                old.unlink(missing_ok=True)


def restore_rendered(directory: Path):
    """Reapply the last completed slot without advancing rotation or history."""
    if not _assignment.acquire(blocking=False):
        return False
    try:
        folder = directory / "desktop"
        slot = (folder / "active-slot").read_text(encoding="ascii").strip()
        if slot not in ("0", "1"):
            return False
        with desktop_wallpaper() as call:
            targets = _targets(call)
            files = {device: folder / f"wallpaper-{slot}-{w}x{h}.jpg"
                     for device, (w, h) in targets.items()}
            if not all(path.is_file() for path in files.values()):
                return False
            for device, path in files.items():
                call(3, ctypes.HRESULT, (ctypes.c_wchar_p, ctypes.c_wchar_p),
                     device, str(path.resolve()))
        return True
    finally:
        _assignment.release()
