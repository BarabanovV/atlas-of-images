"""Offline checks using synthetic provider records and disposable profiles."""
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
