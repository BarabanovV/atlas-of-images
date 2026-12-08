from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock, patch
from xml.etree import ElementTree

from wallpaper_atlas import desktop
from wallpaper_atlas.library import Library
from wallpaper_atlas.platforms.ubuntu import startup as ubuntu
from wallpaper_atlas.platforms.windows import startup as windows


class FirstLoginTests(IsolatedAsyncioTestCase):
    def test_existing_profile_and_opt_out_survive_upgrade(self):
        with TemporaryDirectory() as tmp:
            profile = Path(tmp)
            with patch.object(desktop, "data_directory", return_value=profile):
                self.assertTrue(desktop.new_install(profile, False))
                self.assertFalse(desktop.new_install(profile, True))
                self.assertFalse(desktop.new_install(profile / "other", False))
                prefs = dict(language="ca", rotation_interval="5", rotation_enabled="0",
                             wallpaper_hotkey="Ctrl+Shift+I", follow_pointer="1",
                             collection_keys='["all"]', favorite_weight="2")
                with closing(Library(profile)) as old:
                    for key, value in prefs.items():
                        old.set_preference(key, value)
                    for i in (1, 2):
                        old.db.execute("INSERT INTO images(id,source,source_id,title,page_url,image_url,rights) "
                                       "VALUES (?, 'test', ?, 'work', 'page', 'url', 'CC0')", (i, str(i)))
                    old.db.commit()
                    old.select(1)
                    old.mark_applied(1)
                    old.set_favorite(1, True)
                    old.block(2)
                self.assertFalse(desktop.new_install(profile, False))
                with closing(Library(profile)) as updated:
                    self.assertEqual(dict(updated.db.execute("SELECT key,value FROM preferences")), prefs)
                    self.assertEqual(updated.current()["id"], 1)
                    self.assertEqual(updated.favorites()[0]["id"], 1)
                    self.assertEqual(updated.db.execute("SELECT image_id FROM desktop").fetchone()[0], 1)
                    self.assertEqual(updated.db.execute("SELECT id FROM images WHERE blocked").fetchone()[0], 2)

    async def test_windows_respects_user_and_policy(self):
        states = Mock(DISABLED=0, DISABLED_BY_USER=1, ENABLED=2, DISABLED_BY_POLICY=3, ENABLED_BY_POLICY=4)
        for state in (1, 3, 4):
            task = Mock(state=state)
            for value in (True, False, None):
                self.assertIsNone(await windows._task_state(task, states, value))
            task.request_enable_async.assert_not_called()
            task.disable.assert_not_called()
        task = Mock(state=0)
        task.request_enable_async = AsyncMock(return_value=2)
        self.assertTrue(await windows._task_state(task, states, True))
        task.state = 2
        task.disable.side_effect = lambda: setattr(task, "state", 0)
        self.assertFalse(await windows._task_state(task, states, False))

    def test_store_registration_is_runtime_only(self):
        path = Path(__file__).resolve().parents[1] / "packaging/windows/AppxManifest.xml"
        task = ElementTree.parse(path).find(".//{*}StartupTask")
        self.assertEqual(task.get("Enabled"), "false")
        self.assertEqual(task.get("TaskId"), "WallpaperAtlasStartup")
        with patch.object(desktop, "os") as system, patch.object(windows, "packaged_startup") as request:
            system.name = "nt"
            for packaged in (False, True):
                with patch.object(windows, "is_packaged", return_value=packaged):
                    desktop.enable_first_login(None, ubuntu_session=None)
            request.assert_called_once_with(True)

    def test_snap_respects_disabled_desktop_entry(self):
        with TemporaryDirectory() as tmp, patch.object(desktop, "os") as system, \
                patch.object(ubuntu, "is_snap", return_value=True), \
                patch.object(ubuntu, "entry_path", return_value=Path(tmp) / "atlas.desktop"):
            system.name = "posix"
            profile = Path(tmp)
            desktop.enable_first_login(profile, ubuntu_session=True)
            self.assertTrue(ubuntu.startup_enabled(profile))
            ubuntu.entry_path(profile).write_text("Hidden=true\n", encoding="utf8")
            desktop.enable_first_login(profile, ubuntu_session=True)
            self.assertFalse(ubuntu.startup_enabled(profile))
