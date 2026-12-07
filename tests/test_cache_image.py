from contextlib import closing
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from PIL import Image, ImageOps

from wallpaper_atlas.library import Library


class CacheImageTests(TestCase):
    def test_orientation_size_and_pixels_match_original_pipeline(self):
        with TemporaryDirectory() as tmp, closing(Library(Path(tmp))) as db:
            for index, (mode, size, orientation) in enumerate((
                    ("RGB", (83, 141), 6), ("RGB", (3900, 156), 1), ("L", (39, 75), 8)), 1):
                with self.subTest(mode=mode, orientation=orientation):
                    source = Image.new(mode, size, "white")
                    source.paste("black", (0, 0, 20, 35))
                    exif = Image.Exif()
                    exif[274] = orientation
                    raw = BytesIO()
                    source.save(raw, "JPEG", exif=exif)
                    expected = BytesIO()
                    with Image.open(BytesIO(raw.getvalue())) as image:
                        original = ImageOps.exif_transpose(image)
                        original.thumbnail((3840, 3840), Image.Resampling.LANCZOS)
                        original.convert("RGB").save(expected, "JPEG", quality=92)
                    row = {"id": index, "image_url": "https://example.org/test.jpg"}
                    with patch("wallpaper_atlas.library.open_url", return_value=BytesIO(raw.getvalue())) as download:
                        path = db.prepare(row)
                        self.assertEqual(path.read_bytes(), expected.getvalue())
                        self.assertEqual(db.prepare(row), path)
                        download.assert_called_once()
