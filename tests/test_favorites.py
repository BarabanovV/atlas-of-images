from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from test_collection import sample
from wallpaper_atlas.atlas import AllExcluded, prepare_collection
from wallpaper_atlas.collection import Selection
from wallpaper_atlas.library import Library


class FavoriteTests(TestCase):
    def test_weighted_turns_cover_the_selection_in_every_cycle(self):
        for weight in (1, 2, 3, 5):
            with self.subTest(weight=weight), TemporaryDirectory() as tmp, closing(Library(Path(tmp))) as db:
                selection = Selection(sample(), "all", "en")
                db.import_records(selection.records())
                db.set_favorite(1, True)
                db.set_preference("favorite_weight", str(weight))
                current = None
                with patch.object(db, "prepare", return_value=Path("offline.jpg")):
                    for _ in range(3):
                        cycle = []
                        for _ in range(weight + 5):
                            row, _ = prepare_collection(db, selection, current, None)
                            self.assertNotEqual(row["id"], current)
                            current = row["id"]
                            db.mark_applied(current, turn=row["turn"], remember=True)
                            cycle.append(current)
                        self.assertCountEqual(cycle, [1] * weight + [2, 3, 4, 5, 6])

    def test_profile_restart_refresh_exclusion_and_restore(self):
        data = sample()
        selection = Selection(data, "all", "ru")
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            with closing(Library(root)) as db:
                db.import_records(selection.records())
                item = db.list_images()[0]["id"]
                db.set_favorite(item, True)
                self.assertEqual(db.favorite_weight(), 2)
                db.set_preference("favorite_weight", "5")
            with closing(Library(root)) as db:
                db.import_records(Selection(data, "all", "ca").records())
                self.assertEqual(db.favorite_weight(), 5)
                self.assertEqual([r["id"] for r in db.favorites()], [item])
                with patch.object(db, "prepare", return_value=Path("offline.jpg")):
                    row, _ = prepare_collection(db, Selection(data, "space", "ru"), None, None)
                    self.assertNotEqual(row["id"], item)
                    db.block(item)
                    self.assertFalse(db.favorites())
                    with self.assertRaises(AllExcluded):
                        prepare_collection(db, Selection(data, "portrait", "ru"), None, None)
                    db.restore(item)
                    self.assertEqual(db.favorites()[0]["id"], item)
                    db.set_favorite(item, False)
                    self.assertFalse(db.favorites())
            with closing(Library(root / "other")) as db:
                self.assertFalse(db.favorites())
                self.assertEqual(db.favorite_weight(), 2)
