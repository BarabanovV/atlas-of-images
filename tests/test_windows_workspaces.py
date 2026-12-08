from contextlib import nullcontext
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from PIL import Image

from wallpaper_atlas.platforms.windows import wallpaper as win, workspaces


class WorkspaceTests(unittest.TestCase):
    def test_only_restore_after_switch_settles_and_retry_when_busy(self):
        app = Mock(auto=True)
        with patch.object(workspaces, "current_workspace",
                          side_effect=[1, 1, None, 2, 3, 3, 3, 3, 4, 4]), \
                patch.object(workspaces, "restore_rendered", side_effect=[False, True]) as restore:
            watcher = workspaces.WorkspaceWatcher(app)
            for _ in range(4):
                watcher.check()
            restore.assert_not_called()
            for _ in range(3):
                watcher.check()
            self.assertEqual(restore.call_count, 2)
            app.auto = False
            watcher.check()
            watcher.check()
            self.assertEqual(restore.call_count, 2)
            app.schedule_rotation.assert_not_called()

    @unittest.skipUnless(sys.platform == "win32", "Windows wallpaper COM interface")
    def test_store_reuses_existing_files_and_source_shares_only_matching_aspects(self):
        api = Mock()
        targets = {"small": (32, 18), "large": (64, 36)}
        with TemporaryDirectory() as root, \
                patch.object(win, "desktop_wallpaper", return_value=nullcontext(api)), \
                patch.object(win, "_targets", return_value=targets), \
                patch.object(win, "_sync_virtual_desktops") as sync, \
                patch.object(win, "is_packaged", return_value=True) as packaged:
            directory = Path(root)
            path = directory / "images" / "sample.jpg"
            path.parent.mkdir()
            Image.new("RGB", (20, 30)).save(path)
            win.set_wallpaper(path)
            api.reset_mock()
            with win._assignment:
                self.assertFalse(win.restore_rendered(directory))
            self.assertTrue(win.restore_rendered(directory))
            self.assertEqual([Path(c.args[4]).name for c in api.call_args_list],
                             ["wallpaper-0-32x18.jpg", "wallpaper-0-64x36.jpg"])
            sync.assert_not_called()
            packaged.return_value = False
            win.set_wallpaper(path)
            sync.assert_called_once_with(str((directory / "desktop/wallpaper-1-64x36.jpg").resolve()))
            targets["small"] = (18, 32)
            api.reset_mock()
            self.assertFalse(win.restore_rendered(directory))
            api.assert_not_called()
            win.set_wallpaper(path)
            self.assertEqual(sync.call_count, 1)
