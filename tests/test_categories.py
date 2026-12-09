import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from test_collection import sample
from wallpaper_atlas.atlas import prepare_collection
from wallpaper_atlas.collection import Selection, category_groups, saved_categories
from wallpaper_atlas.library import Library


class CategoryTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.data = sample()
        self.data["records"][-1]["themes"].append({"id": "space-galaxies"})
        for key in ("space-galaxies", "flowers", "unused"):
            self.data["categories"][key] = dict.fromkeys(("en", "ru", "es", "ca"), key)
        self.data["records"][2]["themes"] = [{"id": "flowers"}, {"id": "untranslated"}]

    def library(self, profile="one"):
        db = Library(self.root / profile)
        self.addCleanup(db.close)
        return db

    def test_union_and_nonempty_localized_groups(self):
        groups = category_groups(self.data)
        self.assertIn("flowers", groups["painting"])
        self.assertNotIn("untranslated", groups["painting"])
        self.assertNotIn("unused", groups["space"])
        for lang in ("en", "ru", "es", "ca"):
            keys = ("still-life", "flowers", "space-galaxies", "space-moon")
            rows = Selection(self.data, keys, lang).records()
            self.assertEqual([row.source_id for row in rows], ["still-life", "space"])
            self.assertEqual(Selection(self.data, (), lang).records(), [])

    def test_migration_restart_and_missing_category(self):
        db = self.library()
        self.assertEqual(saved_categories(db), ("all",))
        db.set_preference("catalog_selection", "{}")
        self.assertEqual(saved_categories(db), ())
        db.set_preference("collection_key", "still-life")
        self.assertEqual(saved_categories(db), ("still-life",))
        keys = ("still-life", "space-galaxies")
        db.set_preference("collection_keys", json.dumps(keys))
        self.assertEqual(saved_categories(self.library()), keys)
        self.data["records"][-1]["themes"].pop()
        self.assertFalse(Selection(self.data, keys, "en").records())
        db.set_preference("collection_keys", "broken")
        self.assertEqual(saved_categories(db), ())

    def test_exclusions_survive_refresh_restart_and_cache_loss(self):
        selection = Selection(self.data, ("flowers", "still-life"), "en")
        db = self.library()
        db.import_records(selection.records())
        item = db.list_images()[0]["id"]
        db.select(item)
        db.mark_applied(item)
        self.assertTrue(db.block(item))
        reopened = self.library()
        with patch.object(reopened, "prepare") as prepare:
            with self.assertRaises(ValueError):
                prepare_collection(reopened, selection, None, None)
            prepare.assert_not_called()
        self.assertEqual(reopened.excluded()[0]["id"], item)
        self.assertEqual(reopened.applied()["id"], item)
        self.assertEqual(reopened.current()["id"], item)
        other = self.library("two")
        other.import_records(selection.records())
        self.assertFalse(other.excluded())
        self.assertTrue(reopened.restore(item))
        self.assertEqual(reopened.list_images()[0]["id"], item)

    def test_domain_scoped_topics_and_new_facets(self):
        self.data["records"][-1]["themes"].append({"id": "flowers"})
        self.data["records"][0]["facets"] = {"period": [{"id": "modern"}]}
        self.data["categories"]["modern"] = dict.fromkeys(("en", "ru", "es", "ca"), "Modern")
        self.assertIn("modern", category_groups(self.data)["painting"])
        choice = Selection(self.data, ("painting/flowers", "painting/modern"), "en")
        self.assertEqual({row.source_id for row in choice.records()}, {"still-life", "portrait"})

    def test_picker_collapse_cancel_and_save(self):
        import tkinter as tk
        from wallpaper_atlas.localization import STRINGS
        from wallpaper_atlas.source_dialog import choose_catalog

        try:
            root = tk.Tk()
        except tk.TclError as error:
            self.skipTest(str(error))
        self.addCleanup(root.destroy)

        def widgets(parent):
            for child in parent.winfo_children():
                yield child
                yield from widgets(child)

        for lang, strings in STRINGS.items():
            saved = []
            for commit in (False, True):
                dialog = choose_catalog(root, strings, self.data, lang, ("all",), lambda k: saved.append(k) or True)
                dialog.update()
                buttons = [w for w in widgets(dialog) if isinstance(w, (tk.Button, tk.ttk.Button))]

                def button(text):
                    return next(w for w in buttons if text in w.cget("text"))

                switches = [w for w in widgets(dialog) if isinstance(w, tk.ttk.Checkbutton)]
                self.assertTrue(all(w.instate(["selected"]) for w in switches))
                button("landscape").invoke()
                self.assertFalse(switches[0].instate(["selected"]))
                self.assertTrue(switches[1].instate(["selected"]))
                self.assertIn("/", button("▾   painting").cget("text"))
                switches[0].invoke()
                self.assertTrue(all(w.instate(["selected"]) for w in switches))
                switches[0].invoke()
                self.assertFalse(any(w.instate(["selected"]) for w in switches))
                button("still-life").invoke()
                header = button("▾   painting")
                header.invoke()
                dialog.update()
                self.assertFalse(button("still-life").winfo_ismapped())
                header.invoke()
                button("space-galaxies").invoke()
                button(strings["save_categories" if commit else "cancel"]).invoke()
                self.assertEqual(saved, [("painting/still-life", "space/space-galaxies")] if commit else [])

    def test_thematic_collections_follow_catalog_without_changing_keys(self):
        import tkinter as tk
        from tkinter import ttk
        from wallpaper_atlas.localization import STRINGS
        from wallpaper_atlas.source_dialog import choose_catalog

        try:
            root = tk.Tk()
        except tk.TclError as error:
            self.skipTest(str(error))
        self.addCleanup(root.destroy)

        def widgets(parent):
            for child in parent.winfo_children():
                yield child
                yield from widgets(child)

        self.data["categories"]["untranslated"] = {"en": "Untranslated"}
        self.data["categories"]["christmas"] = dict.fromkeys(STRINGS, "Christmas")
        self.data["records"][0]["themes"] = [{"id": "christmas"}]
        for lang, strings in STRINGS.items():
            for groups in ([], ["unused", "untranslated"], ["christmas"], ["christmas", "flowers"]):
                if groups:
                    self.data["thematic_collections"] = {"painting": groups}
                else:
                    self.data.pop("thematic_collections", None)
                saved = []
                dialog = choose_catalog(root, strings, self.data, lang, ("painting/christmas",),
                                        lambda keys: saved.append(keys) or True)
                controls = list(widgets(dialog))
                buttons = [w for w in controls if isinstance(w, (tk.Button, ttk.Button))]
                titles = [w.cget("text") for w in buttons]
                self.assertEqual(titles.count("Christmas"), 1)
                self.assertNotIn("unused", titles)
                self.assertNotIn("Untranslated", titles)
                headers = [w for w in controls if isinstance(w, tk.Label)
                           and w.cget("text") == strings["thematic_collections"]]
                self.assertEqual(len(headers), int("christmas" in groups))
                if headers:
                    for title, key in (("Christmas", "christmas"), ("flowers", "flowers")):
                        self.assertEqual(controls.index(buttons[titles.index(title)]) > controls.index(headers[0]),
                                         key in groups)
                if "flowers" in groups:
                    buttons[titles.index("flowers")].invoke()
                    buttons[titles.index("still-life")].invoke()
                buttons[titles.index(strings["save_categories"])].invoke()
                selection = Selection(self.data, saved[0], lang)
                self.assertIn("painting/christmas", saved[0])
                self.assertEqual(len(selection.records()), 2 if "flowers" in groups else 1)

    def test_partial_section_survives_saving_and_reopening(self):
        import tkinter as tk
        from tkinter import ttk
        from wallpaper_atlas.localization import STRINGS
        from wallpaper_atlas.source_dialog import choose_catalog

        try:
            root = tk.Tk()
        except tk.TclError as error:
            self.skipTest(str(error))
        self.addCleanup(root.destroy)

        def controls(parent):
            for child in parent.winfo_children():
                yield child
                yield from controls(child)

        keys = ("all",)
        for initial in (True, False):
            saved = []
            dialog = choose_catalog(root, STRINGS["ru"], self.data, "ru", keys, lambda k: saved.append(k) or True)
            dialog.update()
            widgets = list(controls(dialog))
            if initial:
                next(w for w in widgets if isinstance(w, tk.Button) and w.cget("text") == "landscape").invoke()
            switches = [w for w in widgets if isinstance(w, ttk.Checkbutton)]
            self.assertFalse(switches[0].instate(["selected"]))
            self.assertTrue(switches[1].instate(["selected"]))
            next(w for w in widgets if isinstance(w, ttk.Button) and
                 w.cget("text") == STRINGS["ru"]["save_categories"]).invoke()
            keys, = saved
            self.assertEqual(keys, ("painting", "!painting/landscape", "space"))

    def test_excluded_preload_is_rechecked(self):
        from concurrent.futures import Future
        from PIL import Image
        from wallpaper_atlas.desktop import load_card

        db = self.library()
        selection = Selection(self.data, ("still-life", "space-galaxies"), "ru")
        db.import_records(selection.records())
        first, second = db.list_images()
        future = Future()
        future.set_result(first["id"])
        db.block(first["id"])
        Image.new("RGB", (24, 16)).save(db.cache / f"{second['id']}.jpg")
        import inspect
        options = {"preview_size": (24, 16)} if "preview_size" in inspect.signature(load_card).parameters else {}
        result = load_card(self.root / "one", selection, None, None, preload=future, **options)
        self.assertEqual(result[0]["id"], second["id"])

    def test_extended_catalog_preserves_edits_and_does_not_broaden_a_removed_filter(self):
        from copy import deepcopy
        from wallpaper_atlas import collection

        profile = self.root / "changes"
        db = self.library("changes")
        data = deepcopy(self.data)
        data["data_version"] = "2030-01-01.1"
        path = profile / "collection.json"
        data["records"][0]["title"]["original"]["text"] = "Edited title"
        collection.install(data, path)
        keys = ("painting/still-life", "space/space-galaxies")
        db.set_preference("collection_keys", json.dumps(keys))
        selected = Selection(data, keys, "en")
        db.import_records(selected.records())
        item = db.list_images()[0]["id"]
        db.block(item)
        data["data_version"] = "2030-01-01.2"
        data["categories"]["new-topic"] = dict.fromkeys(("en", "ru", "es", "ca"), "New topic")
        extra = deepcopy(data["records"][0])
        extra["record_id"] = "extra"
        extra.pop("genre")
        extra["themes"] = [{"id": "new-topic"}]
        data["records"].append(extra)
        collection.install(data, path)
        updated = collection.load(profile)
        self.assertEqual(Selection(updated, "painting/new-topic", "en").records()[0].source_id, "extra")
        self.assertEqual(len(Selection(updated, "painting", "en").records()), 6)
        self.assertEqual(Selection(updated, "portrait", "en").records()[0].title, "Edited title")
        data["records"][-2]["themes"] = [{"id": "space-moon"}]
        data["data_version"] = "2030-01-01.3"
        collection.install(data, path)
        reopened = self.library("changes")
        self.assertEqual(saved_categories(reopened), keys)
        self.assertFalse(Selection(collection.load(profile), keys, "en").records())
        self.assertEqual([row["id"] for row in reopened.excluded()], [item])

    def test_disabled_genre_wins_over_overlapping_theme(self):
        keys = ("painting", "!painting/still-life", "space")
        selection = Selection(self.data, keys, "ru")
        self.assertTrue(selection.available())
        self.assertNotIn("still-life", [r.source_id for r in selection.records()])
        self.assertEqual(len(selection.records()), len(self.data["records"]) - 1)
        self.assertFalse(Selection(self.data, ("painting", "!painting/missing"), "ru").available())
