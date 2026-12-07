from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from unittest import TestCase
from unittest.mock import Mock, patch

from test_collection import sample
from wallpaper_atlas.collection import Selection
from wallpaper_atlas.library import Library
from wallpaper_atlas.platforms.windows.rotation import Rotation


class RotationTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        self.executor = ThreadPoolExecutor(max_workers=1)
        self.addCleanup(self.executor.shutdown)
        self.selection = Selection(sample(), "all", "en")
        with closing(Library(self.path)) as db:
            db.import_records(self.selection.records())
            self.card = dict(db.list_images()[0]), self.path / "image.jpg"

    def start(self, load, apply):
        with patch("wallpaper_atlas.platforms.windows.rotation.Timer") as timer:
            clock = Rotation(self.executor, self.path, self.selection, None, 300, load, apply)
            self.addCleanup(clock.drain, True)
            return clock, timer

    def test_cancel_during_load_does_not_apply_or_advance_history(self):
        started, resume = Event(), Event()

        def load(*args, **kwargs):
            started.set()
            resume.wait(3)
            return self.card

        apply = Mock()
        clock, _ = self.start(load, apply)
        clock._submit()
        self.assertTrue(started.wait(2))
        clock.drain(cancel=True)
        resume.set()
        self.executor.submit(lambda: None).result(timeout=3)
        apply.assert_not_called()
        with closing(Library(self.path)) as db:
            self.assertIsNone(db.current())
            self.assertIsNone(db.applied())

    def test_late_tick_rearms_once_after_success_and_never_after_cancel(self):
        apply = Mock()
        clock, timer = self.start(Mock(return_value=self.card), apply)
        clock.deadline -= 3600
        with patch("wallpaper_atlas.platforms.windows.rotation.Timer", timer):
            clock._rotate()
        self.assertEqual(timer.call_count, 2)
        self.assertEqual(timer.call_args.args[0], 300)
        self.assertEqual(clock.drain(True), [(self.card, "applied")])
        clock._rotate()
        apply.assert_called_once()
        with closing(Library(self.path)) as db:
            self.assertEqual(db.applied()["id"], self.card[0]["id"])

    def test_apply_failure_stops_and_preserves_history(self):
        clock, timer = self.start(Mock(return_value=self.card), Mock(side_effect=OSError()))
        with self.assertLogs(level="WARNING"):
            clock._rotate()
        self.assertEqual(clock.drain(), [(None, "auto_error")])
        self.assertEqual(timer.call_count, 1)
        with closing(Library(self.path)) as db:
            self.assertIsNone(db.current())
