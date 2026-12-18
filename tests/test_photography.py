from contextlib import closing
from copy import deepcopy
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from PIL import Image

from test_collection import sample
from wallpaper_atlas import collection as c
from wallpaper_atlas.gallery import Gallery
from wallpaper_atlas.gallery_controller import document
from wallpaper_atlas.library import Library
from wallpaper_atlas.photography import LICENSES, source_credit


def photo(key="CC-BY-4.0"):
    page = "https://commons.wikimedia.org/wiki/File:Mountain,_snow.jpg"
    rights = dict(status=key, license_id=key, terms_url=LICENSES[key][1], evidence_url=page,
                  evidence_field="LicenseUrl", checked_on="2026-01-01",
                  notices=["© <Author>", "No warranty"], changes=["Rotation"])
    if key.startswith("CC-BY-") and not key.endswith("-4.0"):
        rights["original_title"] = "La neu"
    return dict(schema_version=1, domain="photography", source="commons", record_id="42",
                record_url=page, creators=["Photographer"], credit_line="Requested credit",
                holding_institution="Wikimedia Commons", title={"original": {"text": "Snow"}},
                image=dict(url="https://upload.wikimedia.org/wikipedia/commons/a/a0/Mountain%2C_snow.jpg",
                           width=2000, height=1600, sha256="d"*64, rights=rights))


class PhotographyTests(TestCase):
    def test_exact_versions_and_original_credit(self):
        for key, (label, url) in LICENSES.items():
            with self.subTest(key=key):
                row = photo(key)
                self.assertTrue(c.eligible(row))
                credit = source_credit(row, "en")
                for part in (label, url, "Photographer", "Requested credit", row["record_url"],
                             "No warranty", "© <Author>", "Rotation"):
                    self.assertIn(part, credit)
                for lang, word in dict(en="ShareAlike", ru="ShareAlike", es="CompartirIgual",
                                       ca="CompartirIgual").items():
                    card = c.as_image(row, lang)
                    self.assertEqual(word in card.rights, key.startswith("CC-BY-SA-"))
                    self.assertTrue(card.rights.endswith(f"{label} · {url}"))
                if key.startswith("CC-BY-") and not key.endswith("-4.0"):
                    self.assertIn("La neu", credit)
                    self.assertIn("La neu", card.rights)
                    del row["image"]["rights"]["original_title"]
                    self.assertFalse(c.eligible(row))
        for key in ("CC-BY-SA-3.0-DE", "CC-BY-ND-4.0", "CC-BY-NC-4.0", "CC-BY-SA-5.0", "public-domain"):
            row = photo("CC-BY-SA-4.0")
            row["image"]["rights"].update(status=key, license_id=key)
            self.assertFalse(c.eligible(row))

    def test_sharealike_credits_in_both_gallery_hosts(self):
        data = sample()
        row = photo("CC-BY-SA-4.0")
        row["image"]["rights"]["notices"].append("</textarea><b>Example</b>")
        data["records"].append(row)
        data["categories"]["photography"] = data["categories"]["painting"]
        with TemporaryDirectory() as tmp, patch.object(c, "load", return_value=data):
            gallery = Gallery(Path(tmp))
            with closing(gallery.library):
                work = next(w for w in gallery.works() if w["section"] == "photography")
                self.assertEqual(work["license"], "CC BY-SA 4.0")
                self.assertIn("© &lt;Author&gt;", work["attribution"]["ru"])
                self.assertIn(row["record_url"], work["attribution"]["ru"])
                self.assertIn("ShareAlike", work["credits"]["ru"])
                self.assertIn("CompartirIgual", work["credits"]["ca"])
                for windows in (True, False):
                    page = document(gallery, windows=windows)
                    self.assertIn('"photoLicenses": ["CC0 1.0", "CC BY 1.0, 2.0, 2.5, 3.0, 4.0", '
                                  '"CC BY-SA 1.0, 2.0, 2.5, 3.0, 4.0"]', page)
                    self.assertIn("https://creativecommons.org/licenses/by-sa/4.0/", page)
                    self.assertIn("&lt;/textarea&gt;&lt;b&gt;Example", page)
                    self.assertNotIn("</textarea><b>Example", page)

    def test_extended_photos_do_not_change_old_readers_counts(self):
        data = dict(sample(), data_version="2026-12-01.2")
        data["categories"]["photography"] = data["categories"]["painting"]
        extra = dict(photo("CC-BY-SA-4.0"), record_id="99")
        data["records"].append(extra)
        self.assertNotIn("additional_sections", c.portable(data))
        self.assertEqual(c.manifest_counts(data)["total_records"], 6)
        data["records"].insert(-1, photo())
        meta = dict(data_version=data["data_version"], records=6, total_records=7, all_records=8)
        c.check_manifest(data, meta)
        for field in ("records", "total_records", "all_records", "counts"):
            with self.assertRaises(ValueError):
                c.check_manifest(data, {**meta, field: 999})
        with self.assertRaises(ValueError):
            c.check_manifest(data, {k:v for k,v in meta.items() if k != "all_records"})
        wire = c.portable(data)
        self.assertEqual(wire["extended_photography"], [extra])
        self.assertEqual(wire["additional_sections"]["photography"], [photo()])
        def encode(w):
            return c.json.dumps(dict(catalog=w, sha256=c.digest(w))).encode()
        self.assertEqual(c.decode(encode(wire)), data)
        for invalid in (None, {}, [], [photo()], [dict(extra, record_id="42")], [dict(extra, domain="painting")]):
            with self.assertRaises(ValueError):
                c.decode(encode(dict(wire, extended_photography=invalid)))
        misplaced = deepcopy(wire)
        misplaced["additional_sections"]["photography"].extend(misplaced.pop("extended_photography"))
        with self.assertRaises(ValueError):
            c.decode(encode(misplaced))
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "collection.json"
            c.install(data, path)
            original = path.read_bytes()
            with patch.object(c, "CATALOG_LIMIT", len(original) - 1), self.assertRaises(ValueError):
                c.install(data, path)
            self.assertEqual(path.read_bytes(), original)
            invalid = deepcopy(wire)
            invalid["extended_photography"][0]["image"]["rights"]["terms_url"] = LICENSES["CC-BY-4.0"][1]
            body = encode(invalid)
            meta.update(schema_version=1, file=path.name, sha256=sha256(body).hexdigest())
            with patch.object(c, "download", side_effect=[c.json.dumps(meta), body]), self.assertRaises(ValueError):
                c.refresh(path.parent, None)
            self.assertEqual(path.read_bytes(), original)

    def test_exact_terms_and_evidence(self):
        for key in LICENSES:
            self.assertTrue(c.eligible(photo(key)))
        for key, value in (("license_id", "CC-BY-SA-4.0"), ("status", "CC-BY-NC-4.0"),
                           ("terms_url", "https://creativecommons.org/licenses/by/3.0/"),
                           ("evidence_url", "https://commons.wikimedia.org/wiki/File:X.jpg"),
                           ("notices", [" "]), ("changes", None), ("evidence_field", "Author")):
            row = photo()
            row["image"]["rights"][key] = value
            self.assertFalse(c.eligible(row), key)
        for key in ("credit_line", "creators", "holding_institution"):
            row = photo()
            del row[key]
            self.assertFalse(c.eligible(row))
        for url in ("https://upload.wikimedia.org/wikipedia/commons/a/a0/Other.jpg",
                    "https://upload.wikimedia.org.example.org/wikipedia/commons/a/a0/Mountain%2C_snow.jpg"):
            row = photo()
            row["image"]["url"] = url
            self.assertFalse(c.eligible(row))
        self.assertFalse(c.eligible(dict(photo(), domain="painting")))

    def test_mixed_catalog_and_persistent_credits(self):
        data = sample()
        for row in data["records"]:
            row["image"].update(width=1200, height=800)
        data["records"].append(photo())
        data["categories"]["photography"] = dict.fromkeys(("en", "ru", "es", "ca"), "Photography")
        c.validate(data)
        with TemporaryDirectory() as tmp, patch.object(c, "load", return_value=data):
            folder = Path(tmp)
            with closing(Library(folder)) as db:
                db.import_records(c.Selection(data, "photography", "ru").records())
                db.mark_applied(1)
                db.set_preference("collection_keys", '["painting"]')
            gallery = Gallery(folder)
            with closing(gallery.library):
                self.assertNotIn(1, gallery.eligible())
                gallery.keys = ("photography",)
                self.assertEqual(gallery.eligible(), {1})
                item = next(w for w in gallery.works() if w["id"] == "1")
                self.assertEqual(item["license"], "CC BY 4.0")
                self.assertIn("© &lt;Author&gt;", item["credits"]["es"])
                self.assertIn("Atlas", item["credits"]["ca"])
                self.assertEqual(item["terms"], LICENSES["CC-BY-4.0"][1])
            with closing(Library(folder)) as db:
                row = db.applied()
                for text in ("Requested credit", "© <Author>", "Rotation", "No warranty", "CC BY 4.0",
                             LICENSES["CC-BY-4.0"][1], "Atlas"):
                    self.assertIn(text, row["rights"])
                self.assertEqual(row["page_url"], photo()["record_url"])

    def test_replaced_original_cannot_reuse_credit_or_cached_image(self):
        output = BytesIO()
        Image.new("RGB", (40, 60)).save(output, "JPEG")
        image = photo()
        image["image"]["sha256"] = sha256(output.getvalue()).hexdigest()
        with TemporaryDirectory() as tmp, closing(Library(Path(tmp))) as db:
            db.import_records([c.as_image(image, "en")])
            with patch("wallpaper_atlas.library.open_url", return_value=BytesIO(output.getvalue())):
                cached = db.prepare(db.image(1))
                self.assertTrue(cached.exists())
            db.import_records([c.as_image(photo(), "en")])
            self.assertFalse(cached.exists())
            with patch("wallpaper_atlas.library.open_url", return_value=BytesIO(output.getvalue())):
                with self.assertRaisesRegex(ValueError, "changed"):
                    db.prepare(db.image(1))

    def test_one_file_and_version_for_both_readers(self):
        with TemporaryDirectory() as tmp:
            directory = Path(tmp)
            data = dict(sample(), data_version="2026-12-01.1")
            data["records"].append(photo())
            data["categories"]["photography"] = dict.fromkeys(("en", "ru", "es", "ca"), "Photography")
            c.install(data, directory / "test")
            content = (directory / "test").read_bytes()
            wire = c.json.loads(content)["catalog"]
            self.assertEqual(len(wire["records"]), 6)
            self.assertEqual(wire["additional_sections"]["photography"], [photo()])
            self.assertEqual(c.decode(content), data)
            meta = dict(schema_version=1, file="collection.json", records=6, total_records=7,
                        data_version=data["data_version"], sha256=sha256(content).hexdigest())
            with patch.object(c, "download", side_effect=[c.json.dumps(meta), content]):
                self.assertTrue(c.refresh(directory, None))
            self.assertEqual((directory / "collection.json").read_bytes(), content)
            for key in ("records", "total_records"):
                with self.assertRaises(ValueError):
                    c.check_manifest(data, {**meta, key: 99})
            wire["additional_sections"]["photography"][0]["domain"] = "painting"
            with self.assertRaises(ValueError):
                c.decode(c.json.dumps({"catalog": wire, "sha256": c.digest(wire)}))
