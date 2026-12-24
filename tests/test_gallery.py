from contextlib import closing
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch

from PIL import Image

from test_collection import sample
from wallpaper_atlas import collection
from wallpaper_atlas.gallery import Gallery, thumbnail, thumbnail_url
from wallpaper_atlas.gallery_controller import GalleryController
from wallpaper_atlas.library import Library


class GalleryTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)
        data = sample()
        for row in data["records"]:
            row["image"].update(width=1200, height=800)
        data["records"][0]["title"]["original"]["text"] = '<b>"Example"</b> | Study'
        with closing(Library(self.directory)) as db:
            db.import_records(collection.Selection(data, "all", "en").records())
            db.mark_applied(2)
            db.set_preference("collection_keys", '["painting/portrait"]')
            db.set_preference("rotation_enabled", "1")
            db.set_preference("rotation_interval", "5")
            db.set_favorite(1, True)
            db.set_favorite(6, True)
        loader = patch("wallpaper_atlas.gallery.collection.load", return_value=data)
        loader.start()
        self.addCleanup(loader.stop)
        self.gallery = Gallery(self.directory)
        self.addCleanup(self.gallery.library.close)

    def test_first_launch_and_restored_timer(self):
        fresh = self.directory / "fresh"
        fresh.mkdir()
        client = GalleryController(fresh, Mock())
        self.addCleanup(client.shutdown)
        client.later = Mock(return_value=0)
        client.change = Mock()
        self.assertIsNone(client.model.profile()["current"])
        client.initialize()
        client.change.assert_not_called()
        client.model.auto = True
        client.initialize()
        client.change.assert_called_once_with(automatic=True)

        restored = GalleryController(self.directory, Mock())
        self.addCleanup(restored.shutdown)
        restored.later = Mock(return_value=0)
        restored.change = Mock()
        restored.initialize()
        restored.later.assert_any_call(300000, restored.automatic)
        restored.change.assert_not_called()
        restored.handle({"action": "apply", "id": "2"})
        restored.change.assert_not_called()
        restored.handle({"action": "apply", "id": "1"})
        restored.change.assert_called_once_with(1, previous=False)

    def test_existing_profile_does_not_expand_on_open(self):
        model = self.gallery
        self.assertEqual(len(list(model.works())), 6)
        self.assertEqual(model.eligible(), {1})
        self.assertTrue(model.auto)
        self.assertEqual(model.minutes, 5)
        self.assertEqual(model.current, 2)
        self.assertEqual(model.favorites, {1, 6})
        self.assertEqual([r.source_id for r in model.selection().records()], ["portrait"])

    def test_empty_or_missing_sections_pause_without_fallback(self):
        model = self.gallery
        model.mark(1, False, True)
        self.assertFalse(model.auto)
        self.assertEqual(model.eligible(), set())
        model.mark(1, False, False)
        self.assertEqual(model.eligible(), {1})
        self.assertIn(1, model.favorites)
        model.save(dict(model.profile(), keys=["photography"], active=True))
        self.assertFalse(model.auto)
        self.assertEqual(model.eligible(), set())
        with self.assertRaises(ValueError):
            model.selection()

    def test_handpicked_set_survives_reopen(self):
        self.gallery.save(dict(self.gallery.profile(), mode="mine", mine=["1", "3"], weight=3, style="blur"))
        self.gallery.mark(1, False, True)
        model = Gallery(self.directory)
        self.addCleanup(model.library.close)
        self.assertEqual(model.eligible(), {3})
        self.assertEqual(model.mine, {1, 3})
        self.assertEqual(model.library.favorite_weight(), 3)
        self.assertEqual(model.style, "blur")
        self.assertEqual(model.applied_style, "glow")

    def test_preview_and_failed_download_leave_applied_work_unchanged(self):
        model = self.gallery
        path = model.library.cache / "3.jpg"
        Image.new("RGB", (240, 160)).save(path)
        self.assertEqual(model.prepare(3), (3, path, None))
        self.assertEqual(model.library.applied()["id"], 2)
        with patch.object(Library, "prepare", side_effect=TimeoutError), self.assertRaises(TimeoutError):
            model.prepare(4)
        self.assertEqual(model.library.applied()["id"], 2)
        model.commit(3, "gallery")
        self.assertEqual(model.current, 3)
        self.assertEqual(model.library.applied()["id"], 3)
        self.assertEqual(model.library.current()["id"], 3)

    def test_pointer_preference_and_license_link_in_the_gallery(self):
        model = self.gallery
        for key in ("1", "0"):
            model.library.set_preference("follow_pointer", key)
            self.assertEqual(model.profile()["follow"], key == "1")
        for work in model.works():
            row = model.rows[int(work["id"])]
            self.assertEqual(work["terms"], row["image"]["rights"]["terms_url"])
            self.assertNotIn(work["terms"], work["credit"])
            self.assertTrue(work["credit"].strip())

    def test_preview_text_and_thumbnail_lookup(self):
        model = self.gallery
        work = next(w for w in model.works() if w["id"] == "1")
        self.assertNotIn("<b>", work["title"])
        self.assertEqual(len(work["title"].split("|")), 4)
        self.assertEqual(work["image"], "atlas://thumb/1")
        row = model.rows[1]
        row["image"]["url"] = "https://openaccess-cdn.clevelandart.org/1/1_print.jpg"
        self.assertTrue(thumbnail_url(row).endswith("1_web.jpg"))
        original = model.library.cache / "1.jpg"
        Image.new("RGB", (1200, 800)).save(original)
        with patch("wallpaper_atlas.gallery.open_url", side_effect=AssertionError):
            data = thumbnail(self.directory, 1, row)
            original.unlink()
            self.assertEqual(thumbnail(self.directory, 1, row), data)


    def test_large_original_served_instead_of_thumbnail(self):
        image = BytesIO()
        Image.new("RGB", (900, 600)).save(image, "JPEG")
        image.seek(16 * 1024 * 1024)
        image.write(b"x")
        image.seek(0)
        with patch("wallpaper_atlas.gallery.open_url", return_value=image) as opener:
            data = thumbnail(self.directory, 1, self.gallery.rows[1])
        opener.assert_called_once()
        with Image.open(BytesIO(data)) as preview:
            self.assertEqual(preview.size, (600, 400))
