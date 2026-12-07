from contextlib import closing
import ctypes
from pathlib import Path
from tempfile import TemporaryDirectory
import time
import tkinter as tk

from PIL import Image
import win32con
import win32gui
import win32ui

from wallpaper_atlas import collection, desktop
from wallpaper_atlas.library import Library


def capture(root, name):
    handle = root.winfo_id()
    size = root.winfo_width(), root.winfo_height()
    screen = root.winfo_screenwidth(), root.winfo_screenheight()
    frame = int(root.frame(), 0)
    print(screen, size)
    src = win32gui.GetWindowDC(handle)
    dc = win32ui.CreateDCFromHandle(src)
    target = dc.CreateCompatibleDC()
    bitmap = win32ui.CreateBitmap()
    bitmap.CreateCompatibleBitmap(dc, *size)
    target.SelectObject(bitmap)
    try:
        for y in (0, size[1] - min(screen[1] - 80, size[1])):
            for x in (0, size[0] - min(screen[0] - 40, size[0])):
                win32gui.SetWindowPos(frame, win32con.HWND_TOP, 5-x, 5-y, 0, 0, win32con.SWP_NOSIZE)
                for _ in range(10):
                    root.update()
                    time.sleep(0.025)
                win32gui.RedrawWindow(handle, None, None, win32con.RDW_UPDATENOW |
                                      win32con.RDW_INVALIDATE | win32con.RDW_ALLCHILDREN)
                root.update()
                target.BitBlt((x, y), (min(size[0]-x, screen[0]-40), min(size[1]-y, screen[1]-80)),
                              dc, (x, y), win32con.SRCCOPY)
        image = Image.frombuffer("RGB", size, bitmap.GetBitmapBits(True), "raw", "BGRX", 0, 1)
        print(name, size)
        image.save(f"screenshots/{name}.png")
    finally:
        target.DeleteDC()
        dc.DeleteDC()
        win32gui.ReleaseDC(handle, src)
        win32gui.DeleteObject(bitmap.GetHandle())


def show(profile, lang, art):
    root = tk.Tk()
    desktop.set_window_icon(root)
    app = desktop.Desktop(root, profile, lang, art)
    app.warm_next = lambda *args: None
    try:
        root.maxsize(2200, 1200)
        root.geometry("1500x900+0+0")
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            root.update()
            if not app.busy and app.photo is not None and app.current:
                break
            time.sleep(0.02)
        assert app.photo is not None
        for _ in range(30):
            root.update()
            time.sleep(0.02)
        capture(root, f"{lang}-{art}")
    finally:
        app.quit()
        app.executor.shutdown(cancel_futures=True)
        app.preview_worker.shutdown(cancel_futures=True)


ctypes.windll.user32.SetProcessDPIAware()
Path("screenshots").mkdir(exist_ok=True)
with TemporaryDirectory() as directory:
    profile = Path(directory)
    collection.refresh(profile, None)
    data = collection.read(profile / "collection.json")
    chosen = []
    for language in ("en", "ru", "es", "ca"):
        with closing(Library(profile)) as db:
            db.import_records(collection.Selection(data, "all", language).records())
            if not chosen:
                rows = {str(r["source_id"]): r for r in db.list_images() if r["source"] == "cma"}
                for key in ("119703", "135185", "104168", "101471", "127224"):
                    try:
                        db.prepare(rows[key], timeout=20)
                    except (OSError, ValueError, KeyError) as exc:
                        print(key, type(exc).__name__)
                        continue
                    chosen.append(rows[key]["id"])
                    if len(chosen) == 1:
                        break
        assert chosen
        for item in chosen:
            show(profile, language, item)
