"""Place the information card in the foreground monitor's work area."""

import ctypes
from ctypes import wintypes as wt


class MonitorInfo(ctypes.Structure):
    _fields_ = [("size", wt.DWORD), ("bounds", wt.RECT), ("work", wt.RECT), ("flags", wt.DWORD)]


def foreground_work_area(follow_pointer=False):
    user = ctypes.WinDLL("user32")
    user.GetForegroundWindow.restype = wt.HWND
    user.GetClassNameW.argtypes = (wt.HWND, wt.LPWSTR, ctypes.c_int)
    user.MonitorFromWindow.argtypes = (wt.HWND, wt.DWORD)
    user.MonitorFromWindow.restype = wt.HANDLE
    user.GetCursorPos.argtypes = (ctypes.POINTER(wt.POINT),)
    user.MonitorFromPoint.argtypes = (wt.POINT, wt.DWORD)
    user.MonitorFromPoint.restype = wt.HANDLE
    user.GetMonitorInfoW.argtypes = (wt.HANDLE, ctypes.POINTER(MonitorInfo))
    return _work_area(user, follow_pointer)


def _pointer_area(user):
    point = wt.POINT()
    if user.GetCursorPos(ctypes.byref(point)):
        return _read_area(user, user.MonitorFromPoint(point, 2))  # MONITOR_DEFAULTTONEAREST
    return None


def _work_area(user, follow_pointer=False):
    if follow_pointer:
        area = _pointer_area(user)
        if area:
            return area
    window = user.GetForegroundWindow()
    name = ctypes.create_unicode_buffer(256)
    if window and user.GetClassNameW(window, name, len(name)) and name.value not in (
        "Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd"
    ):
        area = _read_area(user, user.MonitorFromWindow(window, 0))
        if area:
            return area
    # Explorer's desktop can span all displays. Use the pointer in that case.
    return None if follow_pointer else _pointer_area(user)


def _read_area(user, monitor):
    info = MonitorInfo()
    info.size = ctypes.sizeof(info)
    if monitor and user.GetMonitorInfoW(monitor, ctypes.byref(info)):
        rect = info.work
        if rect.right > rect.left and rect.bottom > rect.top:
            return rect.left, rect.top, rect.right - rect.left, rect.bottom - rect.top
    return None


def card_display(hwnd):
    """Use the card's own monitor, even when the pointer has since moved."""
    user = ctypes.windll.user32
    user.MonitorFromWindow.restype = wt.HANDLE
    monitor = user.MonitorFromWindow(wt.HWND(hwnd), 2)
    area = _read_area(user, wt.HANDLE(monitor))
    dpi = user.GetDpiForWindow(wt.HWND(hwnd))
    return (area, dpi) if area and dpi else None


def card_geometry(area, dpi, position=None):
    x, y, w, h = area
    width = min(round(540 * dpi / 96), round(.85 * w))
    height = min(round(390 * dpi / 96), round(.8 * h))
    left, top = position or (x + (w - width) // 2, y + (h - height) // 2)
    left = max(x, min(left, x + w - width - round(16 * dpi / 96)))
    top = max(y, min(top, y + h - height - round(48 * dpi / 96)))
    return f"{width}x{height}+{left}+{top}"
