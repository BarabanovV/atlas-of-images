"""Offline hidden-window benchmark. Run with the checkout on PYTHONPATH."""
import argparse
import gc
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


def run(directory, baseline):
    data = sample()
    collection.install(data, directory / "collection.json")
    payload = BytesIO()
    with Image.new("RGB", (3840, 2160), "#123456") as image:
        image.save(payload, "JPEG")
    downloads = 0

    def download(*args, **kwargs):
        nonlocal downloads
        downloads += 1
        return BytesIO(payload.getvalue())

    root = tk.Tk()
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
        if monotonic() - start > 90:
            root.quit()
            return
        if not app.busy and len(applied) > len(samples):
            samples.append(proc.memory_info().rss / 2**20)
            if len(samples) == 100:
                app.cancel_rotation()
                root.quit()
                return
        after(5, poll)

    with patch("wallpaper_atlas.library.open_url", download), patch.object(
            desktop, "set_wallpaper", applied.append):
        app = desktop.Desktop(root, directory, "en", None, auto=True)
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
            app.discard_preload()
            app.executor.shutdown(cancel_futures=True)
            if hasattr(app, "preview_worker"):
                app.preview_worker.shutdown(cancel_futures=True)
            root.destroy()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--baseline", action="store_true")
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        run(Path(tmp), args.baseline)
