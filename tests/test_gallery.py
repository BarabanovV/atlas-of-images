from concurrent.futures import Future
from contextlib import closing
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, call, patch
from urllib.error import HTTPError

from PIL import Image

from test_collection import sample
from wallpaper_atlas import collection
from wallpaper_atlas.gallery import Gallery, ThumbnailDeferred, ThumbnailDownloads, retry_after, thumbnail, thumbnail_url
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

    def test_ready_syncs_wallpaper_applied_while_the_gallery_was_loading(self):
        fresh = self.directory / "loading"
        fresh.mkdir()
        client = GalleryController(fresh, Mock())
        self.addCleanup(client.shutdown)
        client.evaluate = Mock()
        client.later = Mock(return_value=0)
        self.assertIsNone(client.model.profile()["current"])
        client.model.auto = True
        desktop = Future()
        desktop.set_result(None)
        client.finished(desktop, 1, "blur", True, False, None)
        client.evaluate.assert_not_called()
        history = client.model.profile()["previous"]
        deadline = client.deadline

        client.handle({"action": "ready"})

        script = client.evaluate.call_args.args[0]
        payload = json.loads(script.removeprefix("receive(").removesuffix(")"))
        self.assertEqual(payload["action"], "applied")
        self.assertEqual(payload["id"], "1")
        self.assertEqual(payload["style"], "blur")
        self.assertFalse(payload["manual"])
        self.assertEqual(client.deadline, deadline)
        self.assertEqual(client.model.profile()["previous"], history)
        client.apply.assert_not_called()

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

    def test_catalog_view_is_remembered_separately_from_wallpaper_preferences(self):
        client = GalleryController(self.directory, Mock())
        self.addCleanup(client.shutdown)
        profile = client.model.profile()
        self.assertEqual(profile["size"], "pair")
        for size in ("solo", "small", "normal", "large", "pair", "solo"):
            client.handle({"action": "view", "size": size})
            self.assertEqual(client.model.profile(), dict(profile, size=size))
        with self.assertRaises(ValueError):
            client.handle({"action": "view", "size": "unknown"})
        reopened = Gallery(self.directory)
        self.addCleanup(reopened.library.close)
        self.assertEqual(reopened.profile(), dict(profile, size="solo"))
        reopened.library.set_preference("gallery_size", "unknown")
        self.assertEqual(client.model.profile(), profile)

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

    def test_interrupted_thumbnail_is_rebuilt_from_the_local_image(self):
        target = self.gallery.library.cache / "1.jpg"
        Image.new("RGB", (240, 160)).save(target)
        data = thumbnail(self.directory, 1, self.gallery.rows[1])
        cached = next((self.directory / "thumbnails").iterdir())
        cached.write_bytes(data[:-5])
        with patch("wallpaper_atlas.gallery.open_url", side_effect=AssertionError):
            self.assertEqual(thumbnail(self.directory, 1, self.gallery.rows[1]), data)
        self.assertEqual(cached.read_bytes(), data)

    def test_missing_rendition_uses_original_but_timeouts_do_not(self):
        row = self.gallery.rows[1]
        url = row["image"]["url"] = "https://openaccess-cdn.clevelandart.org/1/1_print.jpg"
        preview = thumbnail_url(row)
        with patch("wallpaper_atlas.gallery.download_thumbnail", side_effect=TimeoutError) as get:
            with self.assertRaises(TimeoutError):
                thumbnail(self.directory, 1, row)
            get.assert_called_once_with(preview)
        missing = HTTPError(preview, 404, "Not found", {}, None)
        with patch("wallpaper_atlas.gallery.download_thumbnail", side_effect=[missing, b"jpeg"]) as get:
            self.assertEqual(thumbnail(self.directory, 1, row), b"jpeg")
            self.assertEqual(get.call_args_list, [call(preview), call(url)])

    def test_source_backoff_leaves_other_hosts_and_local_files_available(self):
        row = self.gallery.rows[1]
        row["image"]["url"] = "https://openaccess-cdn.clevelandart.org/1/1_print.jpg"
        downloads = ThumbnailDownloads()
        failure = HTTPError(thumbnail_url(row), 429, "Busy", {"Retry-After": "15"}, None)
        with patch("wallpaper_atlas.gallery.monotonic", return_value=100) as clock, \
                patch("wallpaper_atlas.gallery.download_thumbnail", side_effect=[failure, b"other", b"ok"]) as get:
            with self.assertRaises(ThumbnailDeferred) as raised:
                thumbnail(self.directory, 1, row, downloads)
            self.assertEqual(raised.exception.seconds, 15)
            clock.return_value += 6
            with self.assertRaises(ThumbnailDeferred) as raised:
                downloads.fetch("https://openaccess-cdn.clevelandart.org/2/2_web.jpg")
            self.assertEqual(raised.exception.seconds, 9)
            self.assertEqual(get.call_count, 1)
            self.assertEqual(downloads.fetch("https://assets.science.nasa.gov/other.jpg"), b"other")
            Image.new("RGB", (20, 10)).save(self.gallery.library.cache / "1.jpg")
            self.assertTrue(thumbnail(self.directory, 1, row, downloads))
            clock.return_value += 9
            self.assertEqual(downloads.fetch(thumbnail_url(row)), b"ok")
            self.assertEqual(get.call_count, 3)

    def test_retry_after_accepts_http_date_and_has_a_bounded_default(self):
        with patch("wallpaper_atlas.gallery.time", return_value=60):
            self.assertEqual(retry_after("Thu, 01 Jan 1970 00:01:47 GMT"), 47)
        self.assertEqual(retry_after("invalid"), 10)
        self.assertEqual(retry_after("0"), 1)

    def test_same_tile_shares_one_request_and_can_retry_after_cooldown(self):
        client = GalleryController(self.directory, Mock())
        self.addCleanup(client.shutdown)
        client.dispatch = lambda fn, *args: fn(*args)
        client.ready = True
        client.evaluate = Mock()
        responses = []
        first, retry = Future(), Future()
        with patch.object(client.images, "submit", side_effect=[first, retry]) as submit:
            for _ in range(2):
                client.image_request("thumb", 1, responses.append)
            self.assertEqual(submit.call_count, 1)
            first.set_exception(ThumbnailDeferred(4.5))
            client.evaluate.assert_called_once_with("deferThumbnail('1', 4500)")
            self.assertEqual(responses, [b"", b""])
            client.image_request("thumb", 1, responses.append)
            retry.set_result(b"ok")
            self.assertEqual(responses[-1], b"ok")
            self.assertFalse(client.pending)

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
