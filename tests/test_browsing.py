from contextlib import closing
import gc
from pathlib import Path
from tempfile import TemporaryDirectory
import sqlite3
import time
import tkinter as tk
from unittest import TestCase
from unittest.mock import patch

from PIL import Image

from test_collection import sample
from wallpaper_atlas import collection, desktop
from wallpaper_atlas.library import Library


class BrowsingTests(TestCase):
    def tearDown(self):
        self.app = None
        gc.collect()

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

    def test_background_choice_is_persisted_and_does_not_apply_on_selection(self):
        with TemporaryDirectory() as tmp, closing(Library(Path(tmp))) as db, patch.object(
                desktop, "set_wallpaper") as apply:
            data = sample()
            collection.install(data, Path(tmp) / "collection.json")
            db.import_records(collection.Selection(data, "all", "en").records())
            for row in db.list_images():
                Image.new("RGB", (90, 150), "orange").save(db.cache / f"{row['id']}.jpg")
            db.set_preference("background_style", "unknown")
            for expected in ("glow", "gallery"):
                try:
                    root = tk.Tk()
                except tk.TclError as error:
                    self.skipTest(str(error))
                self.app = app = desktop.Desktop(root, Path(tmp), "ru", None)
                try:
                    self.ready()
                    self.assertEqual(app.background_style, expected)
                    if expected == "gallery":
                        app.apply_current()
                        apply.assert_called_once_with(app.current[1], "gallery")
                        break

                    def choose(dialog, parent, focus):
                        self.assertEqual(app.background_choices["gallery"].cget("text"), "Галерея")
                        with patch.object(app, "preference", side_effect=sqlite3.OperationalError()):
                            app.background_choices["blur"].invoke()
                        self.assertEqual(app.background_option.get(), "glow")
                        self.assertTrue(app.settings_error.get())
                        app.background_choices["gallery"].invoke()
                        self.assertIsNone(app.photo)
                        self.assertFalse(app.settings_error.get())
                        dialog.destroy()
                    with patch.object(app, "wait_dialog", choose):
                        app.open_settings()
                    self.ready()
                    self.assertEqual(db.preference("background_style"), "gallery")
                    apply.assert_not_called()
                finally:
                    app.quit()
                    app.executor.shutdown()
                    app.prefetch.shutdown()
                    app.preview_worker.shutdown()
                    del self.app, app, root
                    gc.collect()

    def test_info_tracks_applied_wallpaper_with_visible_and_hidden_preview(self):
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
                Image.new("RGB", (120, 90)).save(db.cache / f"{row['id']}.jpg")
            self.app = app = desktop.Desktop(root, Path(tmp), "en", None, auto=False, interval="5")
            try:
                self.ready()
                app.show_wallpaper_info()
                root.update()
                dialog = app.wallpaper_info
                geometry = dialog.geometry()
                self.assertIsNone(app.info_item)
                app.apply_current()
                first = app.info_item
                self.assertEqual(first, db.applied()["id"])
                app.buttons["next"].invoke()
                self.ready()
                self.assertEqual(first, app.info_item)
                preview = app.current
                with patch.object(app, "rotation_seconds", return_value=1):
                    app.auto = True
                    app.schedule_rotation()
                    for hide in (False, True):
                        if hide:
                            root.withdraw()
                            root.update()
                        previous = app.info_item
                        self.wait(lambda: app.info_item != previous)
                        self.assertIs(app.current, preview)
                        self.assertIs(app.wallpaper_info, dialog)
                        self.assertEqual(dialog.geometry(), geometry)
                        applied = db.applied()
                        self.assertEqual(app.info_item, applied["id"])
                        self.assertIn(applied["title"], app.info_article.get("1.0", "end"))
                    app.toggle_rotation()
                with patch.object(desktop.webbrowser, "open") as source, patch.object(
                        app, "exclude_image") as exclude, patch.object(app, "toggle_favorite") as favorite:
                    app.info_source.invoke()
                    app.info_exclude.invoke()
                    app.info_favorite.invoke()
                    source.assert_called_once_with(applied["page_url"])
                    exclude.assert_called_once_with(applied["id"])
                    favorite.assert_called_once_with(applied["id"])
                apply.side_effect = OSError("test failure")
                with self.assertLogs(desktop.logger, "ERROR"):
                    app.apply()
                self.assertEqual(app.info_item, applied["id"])
                # A batch can end in a failed download after two successful changes.
                other = next(dict(r) for r in db.list_images()
                             if r["id"] not in (app.info_item, preview[0]["id"]))
                db.mark_applied(other["id"])
                app.sync_rotation([(preview, "applied"), ((other, None), "applied"),
                                   (None, "load_error")], keep_preview=True)
                self.assertEqual(app.info_item, other["id"])
                self.assertNotIn(applied["title"] + "\n", app.info_article.get("1.0", "end"))
                app.toggle_wallpaper_info()
                self.assertFalse(dialog.winfo_exists())
                apply.side_effect = None
                app.apply()
                self.assertIsNone(app.wallpaper_info)
                app.toggle_wallpaper_info()
                self.assertEqual(app.info_item, preview[0]["id"])
            finally:
                app.quit()
                app.executor.shutdown()
                app.prefetch.shutdown()
                app.preview_worker.shutdown()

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
                first, second = [f.result()["id"] for f, _ in app.upcoming]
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
                app.background_style = "blur"
                clock.timer.cancel()
                clock._submit()
                self.wait(lambda: bool(clock.completed))
                root.after_cancel(app.rotation_job)
                app.poll_rotation()
                self.assertIs(app.current, card)
                self.assertEqual(db.applied()["id"], app.applied_id)
                self.assertEqual(apply.call_count, 2)
                self.assertEqual(apply.call_args.args[1], "blur")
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
