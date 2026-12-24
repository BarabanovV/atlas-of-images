"""Offline catalog rotation checks with disposable desktop profiles."""
from concurrent.futures import CancelledError, Future
from contextlib import closing
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from unittest import TestCase
from unittest.mock import Mock, patch

from test_collection import sample
from wallpaper_atlas import collection
from wallpaper_atlas.atlas import prepare_collection
from wallpaper_atlas.gallery import Gallery
from wallpaper_atlas.gallery_controller import GalleryController
from wallpaper_atlas.library import Library
from wallpaper_atlas.shuffle import Turn, rotation_order, subject


class CycleTests(TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.data = sample()
        self.enterContext(patch("wallpaper_atlas.gallery.collection.load", return_value=self.data))
        self.fetch = self.enterContext(patch.object(Library, "prepare", return_value=self.root / "example.jpg"))

    def open(self):
        self.model = Gallery(self.root)
        self.addCleanup(self.model.library.close)
        self.db = self.model.library

    def draw(self):
        item, _, turn = self.model.prepare(None, self.model.selection())
        self.model.commit(item, "glow", turn)
        return item

    def progress(self):
        return dict(self.db.db.execute("SELECT image_id,plays FROM rotation_progress"))

    def test_long_cycle_restart_and_upgrade_from_limited_history(self):
        for index in range(125):
            row = deepcopy(self.data["records"][0])
            row["record_id"] = str(index)
            self.data["records"].append(row)
        with closing(Library(self.root)) as old:
            old.import_records(collection.Selection(self.data, "all", "en").records())
            for item in (1, 2, 1, 3):
                old.select(item)
            old.mark_applied(3)
            with old.db:
                old.db.execute("DROP TABLE rotation_progress")
        self.open()
        self.assertEqual(self.progress(), {1: 1, 2: 1, 3: 1})
        played = [1, 2, 3] + [self.draw() for _ in range(109)]
        self.db.close()
        self.open()
        self.assertEqual(len(self.progress()), len(played))
        played.extend(self.draw() for _ in range(131 - len(played)))
        self.assertCountEqual(played, range(1, 132))
        self.assertEqual(self.db.db.execute("SELECT count(*) FROM history").fetchone()[0], 100)
        following = self.draw()
        self.assertNotEqual(following, played[-1])
        self.assertEqual(self.progress(), {following: 1})

    def test_catalog_addition_restore_and_overlapping_filters(self):
        self.open()
        self.model.save(dict(self.model.profile(), keys=["painting", "painting/portrait"]))
        self.model.mark(2, False, True)
        self.assertCountEqual([self.draw() for _ in range(4)], [1, 3, 4, 5])
        self.db.close()
        extra = deepcopy(self.data["records"][0])
        extra["record_id"] = "new"
        self.data["records"].insert(0, extra)
        self.open()
        self.assertEqual(self.draw(), 7)
        self.model.mark(2, False, False)
        self.assertEqual(self.draw(), 2)
        self.assertCountEqual([self.draw() for _ in range(6)], [1, 2, 3, 4, 5, 7])

    def test_direct_choices_and_tiny_selections(self):
        self.open()
        self.model.mark(1, True, True)
        self.model.save(dict(self.model.profile(), mode="mine", mine=["1", "3"], weight=5))
        self.model.prepare(3)
        self.db.select(3)
        self.db.close()
        self.open()
        self.assertFalse(self.progress())
        for _ in range(3):
            self.model.commit(1, "glow")
        self.assertEqual(self.progress(), {1: 1})
        self.assertEqual([self.draw() for _ in range(4)], [3, 1, 3, 1])
        self.model.mark(3, False, True)
        self.assertEqual([self.draw(), self.draw()], [1, 1])

    def test_unreachable_work_gets_another_chance_after_cached_fallback(self):
        self.open()
        for item in range(1, 6):
            self.model.commit(item, "glow")
        self.fetch.side_effect = TimeoutError
        with self.assertRaises(ValueError):
            self.draw()
        self.assertNotIn(6, self.progress())
        cached = self.db.cache / "2.jpg"
        cached.touch()
        self.fetch.side_effect = None
        with patch("wallpaper_atlas.atlas.monotonic", side_effect=[0] + [17] * 6):
            self.assertEqual(self.draw(), 2)
        self.assertNotIn(6, self.progress())
        self.assertEqual(self.draw(), 6)

    def test_cancel_or_failed_apply_cannot_reset_cycle(self):
        self.open()
        for item in range(1, 7):
            self.model.commit(item, "glow")
        before = self.progress()
        stop = Event()
        stop.set()
        with self.assertRaises(CancelledError):
            prepare_collection(self.db, self.model.selection(), 6, stop)
        item, _, turn = self.model.prepare(None, self.model.selection())
        self.assertCountEqual(turn.reset, before)
        client = GalleryController(self.root, Mock())
        self.addCleanup(client.shutdown)
        client.failed = Mock()
        result = Future()
        result.set_exception(OSError("desktop rejected the change"))
        client.finished(result, item, "glow", True, False, turn)
        client.failed.assert_called_once_with(item)
        self.assertEqual(self.progress(), before)
        self.assertEqual(self.db.applied()["id"], 6)
        self.assertEqual(self.db.current()["id"], 6)

    def test_mixed_favorites_and_weight_changes(self):
        self.open()
        for item in (1, 2):
            self.model.mark(item, True, True)
        self.model.save(dict(self.model.profile(), weight=3))
        self.assertCountEqual([self.draw() for _ in range(10)], [1, 2] * 3 + [3, 4, 5, 6])
        self.model.save(dict(self.model.profile(), weight=1))
        self.assertCountEqual([self.draw() for _ in range(6)], range(1, 7))
        # Expanding the weight during the cycle adds one turn per favorite.
        self.model.save(dict(self.model.profile(), weight=2))
        self.assertCountEqual([self.draw(), self.draw()], [1, 2])
        self.model.mark(1, True, False)
        self.assertCountEqual([self.draw() for _ in range(7)], [1, 2, 2, 3, 4, 5, 6])


class SpacingTests(TestCase):
    def test_avoid_recent_title_creator_and_subject_without_skipping_last_work(self):
        rows = [dict(id=i, title=str(i), creator=str(i), favorite=False, plays=0) for i in range(5)]
        topics = {i: str(i) for i in range(5)}
        rows[0].update(title="Snow", plays=1)
        rows[1]["title"] = "SNOW"
        rows[2]["creator"] = rows[0]["creator"]
        topics[3] = topics[0]
        ordered, turn = rotation_order(rows, 0, 1, rows[:1], topics)
        self.assertEqual(ordered[0]["id"], 4)
        self.assertEqual(turn, Turn())
        for row in rows[2:]:
            row["plays"] = 1
        ordered, turn = rotation_order(rows, 0, 1, rows[:1], topics)
        self.assertEqual(ordered[0]["id"], 1)
        self.assertEqual(turn, Turn())

    def test_subject_uses_specific_catalog_tags_before_genre(self):
        record = dict(domain="painting", genre={"id": "still-life"}, themes=[{"id": "holiday"}])
        self.assertEqual(subject(record, {"painting": ["holiday"]}), "still-life")
        record["themes"].append({"id": "flowers"})
        self.assertEqual(subject(record, {"painting": ["holiday"]}), ("flowers",))
