"""Run only on an ephemeral Windows runner. No access to a user's profile."""
import ctypes as c
from ctypes import wintypes as w
from contextlib import closing
from hashlib import sha256
from io import BytesIO
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import time
import tkinter as tk
from unittest.mock import patch

from PIL import Image

from profile_rotation import apply_windows
from test_collection import sample
from wallpaper_atlas.library import Library
from wallpaper_atlas import collection, desktop


class GuiInfo(c.Structure):
    _fields_ = [("size", w.DWORD), ("flags", w.DWORD), ("windows", w.HWND * 6), ("rect", w.RECT)]


def probe(directory):
    user = c.WinDLL("user32", use_last_error=True)
    root = tk.Tk()
    collection.install(sample(), directory / "collection.json")
    original_apply = desktop.set_wallpaper

    def download(url, *args, **kwargs):
        data = BytesIO()
        Image.new("RGB", (640, 480), tuple(sha256(url.encode()).digest()[:3])).save(data, "JPEG")
        return BytesIO(data.getvalue())

    def apply(path, style):
        apply_windows(path, original_apply, style)
        ticks.append(time.monotonic())

    ticks = []
    result = []
    original = root.after

    def check():
        hwnd = int(root.frame(), 0)
        thread = user.GetWindowThreadProcessId(w.HWND(hwnd), None)
        assert thread and len(ticks) >= 2, (thread, len(ticks))
        assert user.PostMessageW(w.HWND(hwnd), 0x0112, 0xf100, 32)
        try:
            info = GuiInfo()
            info.size = c.sizeof(info)
            time.sleep(0.4)
            assert user.GetGUIThreadInfo(thread, c.byref(info))
            flags = info.flags
            start = len(ticks)
            time.sleep(3.5)
            assert user.GetGUIThreadInfo(thread, c.byref(info))
            result.append((flags, info.flags, len(ticks) - start))
        finally:
            user.PostMessageW(w.HWND(hwnd), 0x001f, 0, 0)
            user.PostMessageW(w.HWND(hwnd), 0x0100, 27, 0)

    def schedule(delay, callback=None, *args):
        if callback == app.rotate:
            delay = 300
        return original(delay, callback, *args)

    with patch("wallpaper_atlas.library.open_url", download), \
            patch.object(desktop, "set_wallpaper", apply):
        app = desktop.Desktop(root, directory, "en", None, auto=True)
        app.rotation_seconds = lambda: 0.3
        root.after = schedule
        original(3100, lambda: Thread(target=check, daemon=True).start())
        minimized = []
        def minimize():
            root.iconify()
            minimized.append(len(ticks))

        original(8100, minimize)
        original(11700, root.quit)
        try:
            root.mainloop()
            app.cancel_rotation()
            with closing(Library(directory)) as db:
                assert db.applied()["id"] == db.current()["id"] == app.applied_id == app.current[0]["id"]
                assert len(ticks) == db.db.execute("SELECT count(*) FROM history").fetchone()[0]
            assert root.state() == "iconic" and len(ticks) > minimized[0], "No minimized rotation"
            assert result, "Menu probe did not finish"
            before, after, count = result[0]
            print("Menu flags", before, after, "rotation callbacks during menu", count,
                  "all callback offsets", [round(t - ticks[0], 2) for t in ticks], flush=True)
            assert before & 8 and after & 8, "Windows did not keep its system menu open"
            assert count >= 2, "Fewer than two callbacks while the Windows system menu was open"
        finally:
            app.cancel_rotation()
            app.discard_preload()
            app.executor.shutdown(cancel_futures=True)
            app.preview_worker.shutdown(cancel_futures=True)
            root.destroy()


if __name__ == "__main__":
    if os.environ.get("RUNNER_ENVIRONMENT") != "github-hosted":
        raise SystemExit("Disposable runner required")
    with TemporaryDirectory() as tmp:
        probe(Path(tmp))
