"""Exercise the unpacked x64 payload in an isolated GitHub Windows VM."""
from contextlib import closing
import ctypes as c
from ctypes import wintypes as w
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic, sleep

import psutil
from PIL import Image

from profile_rotation import verify_windows
from test_collection import sample
from windows_menu_probe import GuiInfo
from wallpaper_atlas import collection
from wallpaper_atlas.library import Library


def window(user, pid):
    handles = []

    @c.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
    def visit(hwnd, _):
        owner = w.DWORD()
        user.GetWindowThreadProcessId(w.HWND(hwnd), c.byref(owner))
        if owner.value == pid and user.IsWindowVisible(w.HWND(hwnd)):
            title = c.create_unicode_buffer(128)
            user.GetWindowTextW(w.HWND(hwnd), title, 128)
            if title.value == "Atlas of Images":
                handles.append(hwnd)
        return True

    user.EnumWindows(visit, 0)
    return w.HWND(handles[0]) if handles else None


def state(db):
    row = db.applied()
    return row["id"] if row else None


def next_change(db, previous, number):
    deadline = monotonic() + 85
    while state(db) == previous:
        assert monotonic() < deadline, "Timed out waiting for rotation"
        sleep(.25)
    current = state(db)
    assert db.current()["id"] == current
    assert db.db.execute("SELECT COUNT(*) FROM history").fetchone()[0] == number
    verify_windows(db.cache / f"{current}.jpg")


def check(exe, folder, startup):
    data = sample()
    data["data_version"] = "2099-01-01.1"
    collection.install(data, folder / "collection.json")
    with closing(Library(folder)) as db:
        db.import_records(collection.Selection(data, "all", "en").records())
        for row in db.list_images():
            color = (30 * row["id"], 70, 160)
            Image.new("RGB", (960, 540), color).save(db.cache / f"{row['id']}.jpg")
        db.set_preference("rotation_interval", "1")
        db.set_preference("rotation_enabled", "1")
        args = [exe, "--data-dir", folder, "gui"]
        if startup:
            args.append("--startup")
        process = subprocess.Popen(args, cwd=exe.parent)
        user = c.WinDLL("user32", use_last_error=True)
        try:
            start = monotonic()
            while not state(db) and monotonic() - start < 35:
                assert process.poll() is None
                sleep(.2)
            previous = state(db)
            assert previous, "No initial applied wallpaper"
            proc = psutil.Process(process.pid)
            assert proc.name().lower() == exe.name.lower()
            print(proc.name(), "PID", proc.pid, "RSS", proc.memory_info().rss, "observer", psutil.Process().name())
            verify_windows(db.cache / f"{previous}.jpg")
            sleep(4)
            hwnd = window(user, process.pid)
            if startup:
                assert not hwnd, "Startup unexpectedly opened a visible window"
                next_change(db, previous, 2)
                assert not window(user, process.pid)
                print("Verified one-minute startup rotation with no visible window")
                return
            assert hwnd
            thread = user.GetWindowThreadProcessId(hwnd, None)
            assert user.PostMessageW(hwnd, 0x0112, 0xf100, 32)
            try:
                sleep(.5)
                info = GuiInfo()
                info.size = c.sizeof(info)
                for number in (2, 3):
                    while True:
                        assert user.GetGUIThreadInfo(thread, c.byref(info)) and info.flags & 8
                        assert monotonic() - start < 165, "Timed out with the menu open"
                        current = state(db)
                        if current != previous:
                            break
                        sleep(.25)
                    assert db.current()["id"] == current
                    assert db.db.execute("SELECT COUNT(*) FROM history").fetchone()[0] == number
                    verify_windows(db.cache / f"{current}.jpg")
                    print("Native menu remained open, verified change", number, "at", round(monotonic()-start, 1))
                    previous = current
            finally:
                user.PostMessageW(hwnd, 0x001f, 0, 0)
                user.PostMessageW(hwnd, 0x0100, 27, 0)
            sleep(1)
            assert state(db) == previous
            assert not user.IsHungAppWindow(hwnd)
            user.ShowWindow(hwnd, 6)
            assert user.IsIconic(hwnd)
            next_change(db, previous, 4)
            assert user.IsIconic(hwnd)
            print("Verified one-minute rotation while minimized")
        finally:
            children = []
            if process.poll() is None:
                children = psutil.Process(process.pid).children(recursive=True)
                process.terminate()
            process.wait(timeout=10)
            # WebView2 can hold the disposable profile open after the host exits.
            if children:
                psutil.wait_procs(children, timeout=15)


if __name__ == "__main__":
    if os.environ.get("RUNNER_ENVIRONMENT") != "github-hosted":
        raise SystemExit("Disposable runner required")
    layout = Path(sys.argv[1]).resolve()
    with TemporaryDirectory() as tmp:
        check(layout / "AtlasOfImagesStartup.exe", Path(tmp) / "startup", True)
        check(layout / "AtlasOfImages.exe", Path(tmp) / "foreground", False)
