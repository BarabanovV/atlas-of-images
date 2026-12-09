"""Offline checks using synthetic provider records and disposable profiles."""
from concurrent.futures import Future
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch

from wallpaper_atlas import collection as c
from wallpaper_atlas.desktop import Desktop
from wallpaper_atlas.library import Library


def sample():
    genres = ["portrait", "landscape", "still-life", "seascape", "genre-scene"]
    labels = {key: dict.fromkeys(("en", "ru", "es", "ca"), key)
              for key in genres + ["all", "painting", "space", "space-moon"]}
    records = []
    for key in genres + ["space"]:
        space = key == "space"
        page = "https://science.nasa.gov/example" if space else "https://www.clevelandart.org/art/example"
        host = "assets.science.nasa.gov" if space else "openaccess-cdn.clevelandart.org"
        rights = dict(status="other" if space else "CC0-1.0", evidence_url=page,
                      evidence_field="Credit" if space else "share_license_status",
                      terms_url=c.NASA_TERMS if space else "https://www.clevelandart.org/open-access",
                      checked_on="2026-01-01")
        record = dict(schema_version=1, record_id=key, source="nasa" if space else "cma",
                      record_url=page, domain="space" if space else "painting", credit_line="Example",
                      title={"original": {"text": key}}, image=dict(url=f"https://{host}/{key}.jpg", rights=rights))
        if space:
            record["themes"] = [{"id": "space-moon"}]
        else:
            record["genre"] = {"id": key}
        records.append(record)
    return dict(rules_version=1, data_version="test", categories=labels, records=records)


class CollectionTests(TestCase):
    def test_tray_poll_skips_overlap_and_retries_after_network_failure(self):
        app = Mock(refreshing=False, busy=False, collection=sample())
        app.root.grab_current.return_value = None
        app.check_updates = lambda: Desktop.check_updates(app)
        app.poll_catalog = lambda: Desktop.poll_catalog(app)
        pending = Future()
        app.updater.submit.return_value = pending
        app.poll_catalog()
        finish, timer = app.root.after.call_args_list
        self.assertEqual(timer.args, (900_000, app.poll_catalog))
        timer.args[1]()
        app.updater.submit.assert_called_once_with(c.refresh, app.directory, "test")
        pending.set_exception(TimeoutError())
        with self.assertLogs("wallpaper_atlas.desktop", level="WARNING"):
            finish.args[1]()
        self.assertFalse(app.refreshing)
        app.root.after.call_args.args[1]()
        self.assertEqual(app.updater.submit.call_count, 2)
        app.schedule_rotation.assert_not_called()
        app.navigate.assert_not_called()

    def test_equal_or_older_version_downloads_only_manifest(self):
        with TemporaryDirectory() as tmp:
            for version in ("2026-12-09.3", "2026-12-09.2"):
                manifest = dict(schema_version=1, data_version=version, file="collection.json")
                with patch.object(c, "download", return_value=c.json.dumps(manifest)) as download:
                    self.assertFalse(c.refresh(Path(tmp), "2026-12-09.3"))
                    download.assert_called_once_with("manifest.json", 16384)

    @patch("wallpaper_atlas.desktop.Rotation")
    @patch("wallpaper_atlas.desktop.load")
    def test_refresh_preserves_active_rotation_deadline(self, load, rotation):
        app = Mock(refreshing=False, busy=False, collection=sample(), auto=True,
                   strings={"categories": "Categories"})
        app.root.grab_current.return_value = None
        app.rotation.deadline = 12345
        app.schedule_rotation = lambda: Desktop.schedule_rotation(app)
        app.updater.submit.return_value = Future()
        app.updater.submit.return_value.set_result(True)
        load.return_value = dict(sample(), data_version="2026-12-09.3")
        Desktop.check_updates(app)
        app.root.after.call_args.args[1]()
        self.assertIs(app.collection, load.return_value)
        self.assertEqual(rotation.call_args.kwargs["deadline"], 12345)
        app.navigate.assert_not_called()

    def test_update_keeps_last_good_snapshot(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "collection.json"
            data = dict(sample(), data_version="2026-12-06.10")
            c.install(data, root / "new.json")
            payload = (root / "new.json").read_bytes()
            manifest = dict(schema_version=1, data_version=data["data_version"], file=path.name,
                            sha256=c.sha256(payload).hexdigest(), records=len(data["records"]))
            with patch.object(c, "download", side_effect=[c.json.dumps(manifest), payload]):
                self.assertTrue(c.refresh(root, "2026-12-06.9"))
            manifest["data_version"] = "2026-12-06.11"
            for bad in (b"truncated", payload):
                with patch.object(c, "download", side_effect=[c.json.dumps(manifest), bad]):
                    with self.assertRaises(ValueError):
                        c.refresh(root, data["data_version"])
                self.assertEqual(path.read_bytes(), payload)

    def test_install_and_invalid_replacement(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "collection.json"
            data = sample()
            c.install(data, path)
            original = path.read_bytes()
            self.assertEqual(len(c.Selection(c.load(root), "painting", "en").records()), 5)
            self.assertEqual(c.Selection(c.load(root), "space-moon", "ca").records()[0].source, "nasa")
            data["records"][0]["image"]["rights"]["status"] = "unknown"
            with self.assertRaises(ValueError):
                c.install(data, path)
            self.assertEqual(path.read_bytes(), original)

    def test_clean_checkout_and_existing_preferences(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch.object(c, "BUNDLED", root / "missing.json"):
                self.assertEqual(c.load(root)["records"], [])
            library = Library(root)
            try:
                self.assertEqual(c.initial_key(library), "all")
                library.set_preference("catalog_selection", "{}")
                self.assertEqual(c.initial_key(library), c.LEGACY)
                library.set_preference("collection_key", "space")
                self.assertEqual(c.initial_key(library), "space")
            finally:
                library.close()

    @patch("wallpaper_atlas.desktop.choose_catalog")
    def test_categories_can_open_from_main_window(self, choose):
        app = Mock(settings=None, collection=sample())
        Desktop.open_catalog(app)
        self.assertIs(choose.call_args.args[0], app.root)
        app.wait_dialog.assert_called_once_with(choose.return_value, app.root, choose.return_value)
        app.cancel_rotation.assert_not_called()
        app.schedule_rotation.assert_not_called()
