from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
import time
import tkinter as tk
from unittest import TestCase
from unittest.mock import patch

from PIL import Image

from test_collection import sample
from wallpaper_atlas import collection, desktop
from wallpaper_atlas.library import Library


class BrowsingTests(TestCase):
    def wait(self, condition):
        deadline = time.monotonic() + 8
        while time.monotonic() < deadline:
            self.app.root.update()
            if condition():
                return
            time.sleep(.01)
        self.fail(self.app.status)

    def ready(self):
        self.wait(lambda: not self.app.busy and self.app.photo is not None)

    def test_browse_does_not_replace_timer_and_timer_does_not_replace_preview(self):
        try:
            root = tk.Tk()
        except tk.TclError as error:
            self.skipTest(str(error))
        with TemporaryDirectory() as tmp, closing(Library(Path(tmp))) as db, patch.object(
                desktop, "set_wallpaper") as apply:
            data = sample()
            collection.install(data, Path(tmp) / "collection.json")
            db.import_records(collection.Selection(data, "all", "en").records())
            for row in db.list_images():
                Image.new("RGB", (120, 90), (row["id"] * 30, 90, 75)).save(db.cache / f"{row['id']}.jpg")
            self.app = app = desktop.Desktop(root, Path(tmp), "en", None, auto=True, interval="5")
            try:
                self.ready()
                clock = app.rotation
                self.wait(lambda: len(app.upcoming) == 2 and all(f.done() for f, _ in app.upcoming))
                first, second = [f.result() for f, _ in app.upcoming]
                self.assertEqual(len({first, second, app.applied_id}), 3)
                app.buttons["next"].invoke()
                self.ready()
                self.assertIs(clock, app.rotation)
                self.assertEqual(app.current[0]["id"], first)
                app.buttons["next"].invoke()
                self.ready()
                self.assertEqual(app.current[0]["id"], second)
                self.assertIs(clock, app.rotation)
                app.buttons["previous"].invoke()
                self.ready()
                card = app.current
                clock.timer.cancel()
                clock._submit()
                self.wait(lambda: bool(clock.completed))
                root.after_cancel(app.rotation_job)
                app.poll_rotation()
                self.assertIs(app.current, card)
                self.assertEqual(db.applied()["id"], app.applied_id)
                self.assertEqual(apply.call_count, 2)
                app.show_applied()
                self.ready()
                self.assertEqual(app.current[0]["id"], app.applied_id)
                self.assertIs(clock, app.rotation)
                self.assertEqual(apply.call_count, 2)
                app.buttons["apply"].invoke()
                self.assertIsNot(app.rotation, clock)
                self.assertGreater(app.rotation.deadline - time.monotonic(), 298)
                app.discard_preload()
                root.withdraw()
                root.update()
                with patch.object(app.prefetch, "submit") as extra_worker:
                    app.warm_next()
                    self.assertEqual(len(app.upcoming), 1)
                    app.upcoming[0][0].result(timeout=5)
                    extra_worker.assert_not_called()
                app.toggle_rotation()
                self.assertIsNone(app.rotation)
            finally:
                app.quit()
                app.executor.shutdown()
                app.prefetch.shutdown()
                app.preview_worker.shutdown()
