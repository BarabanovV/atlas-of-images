from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch

from PIL import Image

from wallpaper_atlas.desktop import Desktop, fit_preview


class PreviewTests(TestCase):
    def test_background_and_reopen(self):
        app = Desktop.__new__(Desktop)
        app.buttons = {"apply": Mock()}
        app.busy = False
        app.root, app.preview, app.preview_worker = Mock(), Mock(), Mock()
        app.current = ({"id": 3}, Path("3.jpg"))
        app.preview_future, app.preview_job, app.photo = Mock(), "job", object()
        pending = app.preview_future
        app.preview.winfo_viewable.return_value = False
        app.release_preview()
        app.schedule_preview()
        app.draw_preview()
        pending.cancel.assert_called_once()
        app.root.after.assert_not_called()
        app.preview_worker.submit.assert_not_called()
        self.assertIsNone(app.photo)
        app.buttons["apply"].state.assert_called_with(["disabled"])
        app.preview.winfo_viewable.return_value = True
        app.schedule_preview()
        app.root.after.assert_called_once_with(75, app.draw_preview)
        self.assertEqual(app.current[0]["id"], 3)

    @patch("wallpaper_atlas.desktop.ImageTk.PhotoImage")
    def test_late_completion_after_hide(self, photo):
        app = Desktop.__new__(Desktop)
        app.buttons = {"apply": Mock()}
        app.busy = False
        app.preview, app.preview_future = Mock(), Mock()
        app.preview.winfo_viewable.return_value = False
        app.finish_preview(400, 300, (320, 180))
        photo.assert_not_called()
        self.assertIsNone(app.preview_future)

    def test_preview_preserves_aspect_and_original_file(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "test.jpg"
            Image.new("RGB", (2400, 1600)).save(path)
            self.assertEqual(fit_preview(path, (600, 300), "blur").size, (600, 300))
            with Image.open(path) as image:
                self.assertEqual(image.size, (2400, 1600))

    def test_reopen_keeps_card_and_does_not_select_or_apply(self):
        import tkinter as tk
        from concurrent.futures import ThreadPoolExecutor
        from time import monotonic, sleep

        try:
            root = tk.Tk()
        except tk.TclError as error:
            self.skipTest(str(error))
        self.addCleanup(root.destroy)
        app = Desktop.__new__(Desktop)
        app.buttons = {"apply": Mock()}
        app.busy = False
        app.root = root
        app.ui_scale = 1
        app.background_style = "glow"
        app.preview_ratio = None
        app.preview = tk.Canvas(root, width=320, height=240)
        app.preview.pack()
        app.preview.bind("<Map>", app.schedule_preview)
        app.preview.bind("<Unmap>", app.release_preview)
        app.preview_worker = ThreadPoolExecutor(max_workers=1)
        self.addCleanup(app.preview_worker.shutdown)
        app.photo = app.preview_future = app.preview_job = None
        app.navigate, app.apply = Mock(), Mock()
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "cached.jpg"
            Image.new("RGB", (480, 320)).save(path)
            app.current = ({"id": 7}, path)
            for _ in range(3):
                root.deiconify()
                deadline = monotonic() + 4
                while not app.photo and monotonic() < deadline:
                    root.update()
                    sleep(.01)
                self.assertIsNotNone(app.photo)
                app.buttons["apply"].state.assert_called_with(["!disabled"])
                root.withdraw()
                root.update()
                self.assertIsNone(app.photo)
                self.assertFalse(app.preview.find_all())
                self.assertEqual(app.current[0]["id"], 7)
        app.navigate.assert_not_called()
        app.apply.assert_not_called()

    def test_manual_apply_uses_visible_card_when_windows_rotation_finished_before_poll(self):
        app = Desktop.__new__(Desktop)
        visible = ({"id": 3}, Path("3.jpg"))
        pending = ({"id": 4}, Path("4.jpg"))
        app.current, app.photo, app.busy = visible, object(), False
        app.ids, app.cursor = [3], 0
        app.rotation_job, app.tray = None, None
        app.background_style = "gallery"
        app.wallpaper_info = None
        app.browsing, app.busy = False, False
        app.update_indicator = Mock()
        app.rotation = Mock()
        app.rotation.drain.return_value = [(pending, "applied")]
        app.discard_preload, app.update_controls, app.show_status = Mock(), Mock(), Mock()
        app.release_preview, app.write_article, app.schedule_preview = Mock(), Mock(), Mock()
        app.article, app.directory = Mock(), Path("profile")
        app.schedule_rotation = Mock()
        with patch("wallpaper_atlas.desktop.set_wallpaper") as wallpaper, patch(
                "wallpaper_atlas.desktop.Library") as library:
            app.apply_current()
            wallpaper.assert_called_once_with(visible[1], "gallery")
            library.return_value.mark_applied.assert_called_once_with(3, turn=None)
        self.assertEqual((app.current, app.applied_id, app.ids[app.cursor]), (visible, 3, 3))
        self.assertEqual(app.ids, [3, 4])
        app.schedule_rotation.assert_called_once()

    def test_manual_apply_ignores_incomplete_preview(self):
        app = Desktop.__new__(Desktop)
        app.current, app.photo = ({"id": 3}, Path("3.jpg")), None
        app.apply, app.cancel_rotation, app.schedule_rotation = Mock(), Mock(), Mock()
        for app.busy, app.photo in [(False, None), (True, object())]:
            app.apply_current()
        app.apply.assert_not_called()
        app.cancel_rotation.assert_not_called()
