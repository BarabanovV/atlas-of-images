"""Offline hidden-window benchmark. Run with the checkout on PYTHONPATH."""
import argparse
import ctypes
import gc
from hashlib import sha256
import os
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from time import process_time, monotonic
import tkinter as tk
from unittest.mock import patch

from PIL import Image
import psutil

from test_collection import sample
from wallpaper_atlas import collection, desktop
from wallpaper_atlas.library import Library


def apply_windows(path, original, style):
    if style is None:
        original(path)
    else:
        original(path, style)
    verify_windows(path)


def verify_windows(path):
    from wallpaper_atlas.platforms.windows.wallpaper import desktop_wallpaper, monitors
    with desktop_wallpaper() as call:
        targets = list(monitors(call))
        assert targets
        for device, size in targets:
            value = ctypes.c_void_p()
            call(4, ctypes.HRESULT, (ctypes.c_wchar_p, ctypes.POINTER(ctypes.c_void_p)),
                 device, ctypes.byref(value))
            try:
                actual = Path(ctypes.wstring_at(value))
                assert actual.is_file(), ("Windows wallpaper file missing", actual.name)
                with Image.open(actual) as rendered, Image.open(path) as source:
                    assert rendered.size == size, (rendered.size, size)
                    pixel = rendered.convert("RGB").getpixel((size[0] // 2, size[1] // 2))
                    expected = source.getpixel((0, 0))
                    assert max(abs(a-b) for a, b in zip(pixel, expected)) < 10, (actual.name, pixel, expected)
            finally:
                ctypes.windll.ole32.CoTaskMemFree(value)


def run(directory, baseline, native=False):
    data = sample()
    collection.install(data, directory / "collection.json")
    payload = BytesIO()
    with Image.new("RGB", (3840, 2160), "#123456") as image:
        image.save(payload, "JPEG")
    downloads = 0

    def download(*args, **kwargs):
        nonlocal downloads
        downloads += 1
        if native:
            stream = BytesIO()
            color = tuple(sha256(args[0].encode()).digest()[:3])
            with Image.new("RGB", (3840, 2160), color) as img:
                img.save(stream, "JPEG")
            stream.seek(0)
            return stream
        return BytesIO(payload.getvalue())

    root = tk.Tk()
    def fail_callback(exc, value, tb):
        import traceback
        traceback.print_exception(exc, value, tb)
        root.quit()

    root.report_callback_exception = fail_callback
    root.withdraw()
    proc = psutil.Process()
    samples = []
    applied = []
    start = monotonic()
    after = root.after

    def accelerate(delay, callback=None, *args):
        if callback == app.rotate:
            delay = 15
        elif callback == app.warm_next:
            delay = 1
        return after(delay, callback, *args)

    def poll():
        if monotonic() - start > (240 if native else 90):
            root.quit()
            return
        if not app.busy and app.status in ("auto_error", "load_error", "apply_error"):
            root.quit()
            return
        if not app.busy and len(applied) > len(samples) and app.current and app.current[1] == applied[-1]:
            if native:
                db = Library(directory)
                try:
                    assert db.applied()["id"] == app.current[0]["id"] == db.current()["id"]
                finally:
                    db.close()
            samples.append(proc.memory_info().rss / 2**20)
            if len(samples) == 100:
                app.cancel_rotation()
                root.quit()
                return
        after(5, poll)

    original = desktop.set_wallpaper

    def apply(path, style=None):
        if native:
            apply_windows(path, original, style)
        applied.append(path)

    with patch("wallpaper_atlas.library.open_url", download), patch.object(
            desktop, "set_wallpaper", apply):
        app = desktop.Desktop(root, directory, "en", None, auto=True)
        app.rotation_seconds = lambda: 0.1
        root.after = accelerate
        after(5, poll)
        cpu = process_time()
        try:
            root.mainloop()
            cpu = process_time() - cpu
            assert len(samples) == len(applied) == 100, len(samples)
            assert 0 < downloads < 100
            assert all(a != b for a, b in zip(applied, applied[1:]))
            print(f"Hidden Tk preview retained: {app.photo is not None}")
            if not baseline:
                assert app.photo is None
            gc.collect()
            print(f"RSS after GC {proc.memory_info().rss / 2**20:.1f} MiB")
            idle = process_time()
            after(1000, root.quit)
            root.mainloop()
            print(f"Idle CPU over one second: {(process_time()-idle)*100:.2f}% of one core")
            db = Library(directory)
            try:
                assert db.applied()["id"] == app.current[0]["id"]
            finally:
                db.close()
            print(f"100 rotations, {downloads} cache misses, CPU {cpu * 10:.2f} ms/change")
            print("RSS MiB every 10 changes:", [round(v, 1) for v in samples[9::10]])
            print(f"Highest sampled RSS {max(samples):.1f} MiB, screen {root.winfo_screenwidth()}x{root.winfo_screenheight()}")
        finally:
            app.cancel_rotation()
            app.discard_preload()
            app.executor.shutdown(cancel_futures=True)
            if hasattr(app, "preview_worker"):
                app.preview_worker.shutdown(cancel_futures=True)
            root.destroy()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--baseline", action="store_true")
    parser.add_argument("--windows-runner", action="store_true")
    args = parser.parse_args()
    if args.windows_runner and (os.name != "nt" or os.getenv("RUNNER_ENVIRONMENT") != "github-hosted"):
        raise SystemExit("Requires a disposable Windows runner")
    with TemporaryDirectory() as tmp:
        run(Path(tmp), args.baseline, args.windows_runner)
