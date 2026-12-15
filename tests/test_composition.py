from io import BytesIO
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless

from PIL import Image, ImageChops, ImageOps

from wallpaper_atlas.composition import BACKGROUND_STYLES, compose_wallpaper, save_wallpaper


class CompositionTests(TestCase):
    def test_only_the_margins_change(self):
        image = Image.new("RGB", (39, 67), "#436da5")
        image.paste("#ab4217", (1, 1, 38, 66))
        for size in ((160, 90), (79, 181), (39, 68), (40, 67)):
            fitted = ImageOps.contain(image, size, Image.Resampling.LANCZOS)
            x, y = ((a - b) // 2 for a, b in zip(size, fitted.size))
            results = set()
            for style in BACKGROUND_STYLES:
                frame = compose_wallpaper(image, size, style)
                self.assertEqual(frame.size, size)
                center = frame.crop((x, y, x + fitted.width, y + fitted.height))
                self.assertIsNone(ImageChops.difference(center, fitted).getbbox())
                results.add(frame.tobytes())
            self.assertEqual(len(results), 3)

    def test_exact_fit_and_very_small_previews(self):
        image = Image.new("RGBA", (16, 9), (50, 20, 10, 255))
        for style in BACKGROUND_STYLES:
            self.assertEqual(compose_wallpaper(image, image.size, style), image.convert("RGB"))
            for size in ((1, 2), (2, 1), (1, 1)):
                self.assertEqual(compose_wallpaper(image, size, style).size, size)

    def test_stable_subtle_dither_and_rgb_jpeg(self):
        for color in ("#282522", "#cfcfcf"):
            image = Image.new("RGB", (200, 400), color)
            frame = compose_wallpaper(image, (768, 400))
            self.assertEqual(frame, compose_wallpaper(image, frame.size, "glow"))
            column = frame.crop((121, 0, 122, 400))
            for low, high in column.getextrema():
                self.assertLessEqual(1, high - low)
                self.assertLessEqual(high - low, 2)
            data = BytesIO()
            save_wallpaper(frame, data)
            with Image.open(data) as decoded:
                self.assertEqual(decoded.info["adobe_transform"], 0)
                self.assertEqual(decoded.size, frame.size)
                self.assertEqual(decoded.getpixel((384, 200)), image.getpixel((0, 0)))

    @skipUnless(sys.platform == "win32", "Windows Imaging Component")
    def test_windows_decodes_the_wallpaper_colors(self):
        image = Image.new("RGB", (200, 400), "#2486b9")
        with TemporaryDirectory() as tmp:
            for style in BACKGROUND_STYLES:
                save_wallpaper(compose_wallpaper(image, (768, 400), style), Path(tmp) / f"{style}.jpg")
            subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", """
                $ErrorActionPreference = 'Stop'
                Add-Type -AssemblyName PresentationCore
                foreach ($file in Get-ChildItem *.jpg) {
                    $frame = [Windows.Media.Imaging.BitmapFrame]::Create([uri]$file.FullName)
                    $rgb = [Windows.Media.Imaging.FormatConvertedBitmap]::new(
                        $frame, [Windows.Media.PixelFormats]::Rgb24, $null, 0)
                    $pixel = [byte[]]::new(3)
                    $rgb.CopyPixels([Windows.Int32Rect]::new(384, 200, 1, 1), $pixel, 3, 0)
                    if ([math]::Abs($pixel[0]-36) -gt 3 -or [math]::Abs($pixel[1]-134) -gt 3 -or
                        [math]::Abs($pixel[2]-185) -gt 3) {
                        throw "Incorrect RGB in $file ($pixel)"
                    }
                }
            """], check=True, cwd=tmp, timeout=30)
