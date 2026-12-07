from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from test_collection import sample
from wallpaper_atlas.atlas import AllExcluded, prepare_collection, rotation_order
from wallpaper_atlas.collection import Selection
from wallpaper_atlas.library import Library


class FavoriteTests(TestCase):
    def test_weighted_groups_keep_history_and_avoid_repeats(self):
        rows = [{"id": i, "favorite": i in (1, 3)} for i in range(5)]
        for weight in (2, 3, 5):
            first = []
            with patch("wallpaper_atlas.atlas.random.randrange", side_effect=range(weight + 3)) as roll:
                for _ in range(weight + 3):
                    draw = rotation_order(rows, 3, weight)
                    self.assertNotIn(3, [r["id"] for r in draw])
                    first.append(draw[0]["id"])
                roll.assert_called_with(weight + 3)
            self.assertEqual(first.count(1), weight)
            self.assertEqual(first.count(0), 3)
        self.assertEqual(rotation_order(rows, None, 1), rows)
        self.assertEqual(rotation_order(rows[:1], 0, 5), rows[:1])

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
