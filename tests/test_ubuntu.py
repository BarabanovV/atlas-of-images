"""Ubuntu adapter checks. Never write to the user's GNOME settings."""

import os
from pathlib import Path
import subprocess
import sys
import tkinter as tk
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from unittest.mock import Mock, patch

from PIL import Image

from wallpaper_atlas.platforms.ubuntu import startup, wallpaper
from wallpaper_atlas.platforms.ubuntu.typography import font_factor
from wallpaper_atlas.platforms.ubuntu.monitors import compositor_position, displays, primary_monitor, render, window_geometry, window_monitor


class TypographyTests(TestCase):
    def test_mixed_dpi_after_login_and_after_relaunch(self):
        self.assertEqual(font_factor(8960, 4480, 322, 322), 2)
        self.assertEqual(font_factor(8960, 4480, 653, 322), 1)
        self.assertEqual(font_factor(1280, 1280, 345, 346), 1)
        self.assertEqual(font_factor(1280, 1280, 690, 345), 0.5)
        self.assertEqual(font_factor(0, 0, 345, 346), 1)


class CompositionTests(TestCase):
    @patch("tkinter.Toplevel")
    def test_wait_for_mutter_to_finish_placing_the_probe(self, toplevel):
        root = tk.Tcl()
        root.wait_variable = lambda variable: root.tk.call("vwait", str(variable))
        probe = toplevel.return_value

        def configure():
            placed = probe.bind.call_args.args[1]
            placed(Mock(widget=probe, x=67, y=32, width=16, height=16))
            root.after(5, placed, Mock(widget=probe, x=1784, y=376, width=16, height=16))

        probe.deiconify.side_effect = configure
        self.assertEqual(compositor_position(root), (1792, 384))
        probe.destroy.assert_called_once()
        self.assertFalse(root.tk.call("after", "info"))

    @patch.dict(os.environ, {"XDG_SESSION_TYPE": "wayland", "XDG_CURRENT_DESKTOP": "GNOME"})
    @patch("wallpaper_atlas.platforms.ubuntu.monitors.randr_monitors", return_value=[(0, 0, 1280, 800, True)])
    @patch("wallpaper_atlas.platforms.ubuntu.monitors.compositor_position")
    def test_single_monitor_skips_probe(self, position, screens):
        self.assertEqual(window_monitor(Mock(), True), (0, 0, 1280, 800))
        position.assert_not_called()

    @patch.dict(os.environ, {"XDG_SESSION_TYPE": "wayland", "XDG_CURRENT_DESKTOP": "ubuntu:GNOME"})
    @patch("wallpaper_atlas.platforms.ubuntu.monitors.randr_monitors")
    @patch("wallpaper_atlas.platforms.ubuntu.monitors.compositor_position")
    def test_fresh_monitor_per_open_despite_stale_xwayland_pointer(self, position, screens):
        primary = (0, 0, 5120, 2880)
        secondary = (5120, 342, 3840, 2160)
        screens.return_value = [(*primary, True), (*secondary, False)]
        root = Mock()
        root.winfo_pointerxy.return_value = (7638, 1121)
        position.side_effect = [(2560, 1440), (7040, 1422), None]
        self.assertEqual(window_monitor(root, False), primary)
        position.assert_not_called()
        self.assertEqual(window_monitor(root, True), primary)
        self.assertEqual(window_monitor(root, True), secondary)
        root.winfo_pointerxy.assert_not_called()
        self.assertEqual(window_monitor(root, True), secondary)
        root.winfo_pointerxy.assert_called_once()

    @patch.dict(os.environ, {"XDG_SESSION_TYPE": "x11"})
    @patch("wallpaper_atlas.platforms.ubuntu.monitors.randr_monitors")
    @patch("wallpaper_atlas.platforms.ubuntu.monitors.compositor_position")
    def test_native_x11_uses_pointer_directly(self, position, screens):
        screens.return_value = [(0, 0, 1920, 1080, True), (1920, 0, 1920, 1080, False)]
        root = Mock()
        root.winfo_pointerxy.return_value = (2500, 760)
        self.assertEqual(window_monitor(root, True), (1920, 0, 1920, 1080))
        position.assert_not_called()

    @patch("wallpaper_atlas.platforms.ubuntu.monitors.subprocess.run")
    def test_center_uses_offset_primary_instead_of_combined_desktop(self, run):
        run.return_value.stdout = ("Monitors: 2\n"
                                   " 0: +HDMI-1 1920/350x1080/200+0+0 HDMI-1\n"
                                   " 1: +*DP-2 2560/600x1440/340+1920+80 DP-2\n")
        monitor = primary_monitor(4480, 1520)
        self.assertEqual(window_geometry(monitor), (1920, 1080, 2240, 260))
        self.assertEqual(primary_monitor(4480, 1520, (1800, 80)), (0, 0, 1920, 1080))
        self.assertEqual(primary_monitor(4480, 1520, (10, 1400)), monitor)

    @patch.dict(os.environ, {"ATLAS_SNAP": "1", "SNAP_NAME": "atlas-of-images"})
    @patch("wallpaper_atlas.platforms.ubuntu.monitors.subprocess.run")
    def test_snap_uses_active_outputs_and_limits_fractional_scaling(self, run):
        run.return_value.stdout = ("Monitors: 2\n"
                                   " 0: +*DP-2 5120/600x2880/340+0+0 DP-2\n"
                                   " 1: +HDMI-1 3840/350x2160/200+5120+342 HDMI-1\n")
        screens = displays()
        self.assertEqual(screens, [(0, 0, 5120, 2880, 5120, 2880),
                                   (5120, 342, 3840, 2160, 3840, 2160)])
        with patch("wallpaper_atlas.platforms.ubuntu.monitors.compose_wallpaper") as compose:
            image = Image.new("RGB", (20, 40))
            self.assertEqual(render(image, screens, "blur")[1], "scaled")
            compose.assert_called_once_with(image, (3840, 2160), "blur")
        run.side_effect = subprocess.TimeoutExpired("xrandr", 2)
        self.assertEqual(displays(), [])

    def test_same_aspect_uses_largest_physical_mode(self):
        portrait = Image.new("RGB", (20, 40), "red")
        screens = [(0, 0, 256, 144, 384, 216), (256, 17, 192, 108, 192, 108)]
        canvas, mode = render(portrait, screens)
        self.assertEqual((canvas.size, mode), ((384, 216), "scaled"))

    def test_spanned_preserves_each_visible_region_and_offset(self):
        image = Image.new("RGB", (100, 100), "white")
        image.paste("red", (0, 0, 100, 10))
        image.paste("blue", (0, 90, 100, 100))
        canvas, mode = render(image, [(-200, 50, 200, 100, 200, 100), (0, 0, 100, 200, 100, 200)])
        self.assertEqual((canvas.size, mode), ((300, 200), "spanned"))
        self.assertEqual(canvas.getpixel((10, 10)), (0, 0, 0))
        for x in (100, 250):
            self.assertEqual(canvas.getpixel((x, 52)), (255, 0, 0))
            self.assertEqual(canvas.getpixel((x, 147)), (0, 0, 255))


@skipUnless(sys.platform == "linux", "Ubuntu GNOME")
class UbuntuTests(TestCase):
    def test_snap_autostart_reuses_wrapper_and_does_not_open_hidden_instance(self):
        try:
            from wallpaper_atlas.platforms.ubuntu.session import register
        except ImportError:
            self.skipTest("PyGObject unavailable")
        with TemporaryDirectory() as tmp, patch.dict(os.environ, {
            "ATLAS_SNAP": "1", "SNAP_NAME": "atlas-of-images", "SNAP_USER_DATA": tmp,
        }):
            profile = Path(tmp) / "common"
            startup.set_startup(profile, True)
            entry = Path(tmp) / ".config/autostart/atlas-of-images.desktop"
            self.assertIn("Exec=atlas-of-images --startup\n", entry.read_text())
            first = register(profile, True)
            with first.lock:
                self.assertIsNone(register(profile, True))
                self.assertFalse(first.take_activation())
                self.assertIsNone(register(profile, False))
                self.assertTrue(first.take_activation())
                self.assertFalse(first.take_activation())
            with register(profile, False).lock:
                pass
            startup.set_startup(profile, False)
            self.assertFalse(entry.exists())

    def test_login_entry_scoped_to_profile(self):
        with TemporaryDirectory() as tmp, patch.dict(os.environ, {"XDG_CONFIG_HOME": tmp}):
            directory = Path(tmp) / "Art 100% $HOME"
            other = Path(tmp) / "other"
            startup.set_startup(directory, True)
            self.assertTrue(startup.startup_enabled(directory))
            self.assertFalse(startup.startup_enabled(other))
            content = startup.entry_path(directory).read_text()
            self.assertIn("100%%", content)
            self.assertIn('"--startup"', content)
            startup.set_startup(directory, False)
            self.assertFalse(startup.startup_enabled(directory))

    def test_matching_monitors_reuse_full_jpeg_without_decoding(self):
        values = {"picture-options": "zoom", "picture-uri": "", "picture-uri-dark": ""}

        def settings(operation, schema, key, *args):
            if operation == "writable":
                return "true"
            if operation == "set":
                values[key] = args[0]
            return values[key]

        screens = [(0, 0, 128, 72, 256, 144), (128, 0, 192, 108, 192, 108)]
        with TemporaryDirectory() as tmp, patch.dict(os.environ, {"XDG_CURRENT_DESKTOP": "GNOME"}):
            image = Path(tmp) / "images" / "test.jpg"
            image.parent.mkdir()
            Image.new("RGB", (384, 216), "blue").save(image, quality=88)
            with patch.object(wallpaper, "gsettings", settings), patch.object(
                    wallpaper, "displays", return_value=screens), patch.object(
                    wallpaper, "render", side_effect=AssertionError("unexpected render")):
                wallpaper.set_wallpaper(image)
                first, = (Path(tmp) / "desktop").glob("gnome-*.jpg")
                self.assertEqual(values["picture-uri"], first.as_uri())
                self.assertEqual(first.read_bytes(), image.read_bytes())
                wallpaper.set_wallpaper(image)
                self.assertNotEqual(values["picture-uri"], first.as_uri())
                self.assertEqual(values["picture-uri"], values["picture-uri-dark"])
                self.assertEqual(values["picture-options"], "scaled")
                image.unlink()
                self.assertTrue(first.exists())

    def test_quick_changes_never_reuse_a_cached_uri_for_different_pixels(self):
        values = {"picture-options": "zoom", "picture-uri": "", "picture-uri-dark": ""}

        def settings(operation, schema, key, *args):
            if operation == "writable":
                return "true"
            if operation == "set":
                values[key] = args[0]
            return values[key]

        with TemporaryDirectory() as tmp, patch.dict(os.environ, {"XDG_CURRENT_DESKTOP": "GNOME"}):
            image = Path(tmp) / "images" / "test.jpg"
            image.parent.mkdir()
            folder = Path(tmp) / "desktop"
            folder.mkdir()
            other = folder / "gnome-personal.jpg"
            other.write_bytes(b"keep")
            cached = {}
            screens = [(0, 0, 128, 72, 256, 144), (128, 0, 192, 108, 192, 108)]
            with patch.object(wallpaper, "gsettings", settings), patch.object(
                    wallpaper, "displays", return_value=screens):
                for color in ("red", "blue", "green", "yellow", "blue", "red"):
                    Image.new("RGB", (192, 108), color).save(image)
                    wallpaper.set_wallpaper(image)
                    uri = values["picture-uri"]
                    self.assertEqual(uri, values["picture-uri-dark"])
                    output, = (f for f in folder.iterdir() if f.as_uri() == uri)
                    self.assertEqual(cached.setdefault(uri, output.read_bytes()), image.read_bytes())
                    self.assertLessEqual(len(list(folder.iterdir())), 4)
            self.assertEqual(other.read_bytes(), b"keep")

    def test_failed_write_keeps_previous_render_and_both_settings(self):
        original = {"picture-options": "'zoom'", "picture-uri": "'file:///old'",
                    "picture-uri-dark": "'file:///dark'"}
        values = original.copy()

        def settings(operation, schema, key, *args):
            if operation == "get":
                return values[key]
            if operation == "writable":
                return "true"
            if key == "picture-uri-dark":
                raise OSError("locked")
            values[key] = args[0]

        with TemporaryDirectory() as tmp, patch.dict(os.environ, {"XDG_CURRENT_DESKTOP": "ubuntu:GNOME"}):
            image = Path(tmp) / "images" / "test.jpg"
            image.parent.mkdir()
            Image.new("RGB", (12, 6), "red").save(image)
            active = Path(tmp) / "desktop" / "gnome-0.jpg"
            active.parent.mkdir()
            active.write_bytes(b"previous")
            original["picture-uri"] = values["picture-uri"] = f"'{active.as_uri()}'"
            with patch.object(wallpaper, "gsettings", settings), patch.object(
                    wallpaper, "displays", return_value=[(0, 0, 40, 30, 40, 30)]):
                with self.assertRaises(OSError):
                    wallpaper.set_wallpaper(image)
            self.assertEqual(values, original)
            self.assertEqual(active.read_bytes(), b"previous")
            self.assertEqual(list(active.parent.iterdir()), [active])

    def test_gnome_shortcut_round_trip_and_collision(self):
        try:
            import gi
            gi.require_version("Gtk", "3.0")
            from gi.repository import Gio
            if not Gio.SettingsSchemaSource.get_default().lookup("org.gnome.settings-daemon.plugins.media-keys", True):
                self.skipTest("GNOME media keys unavailable")
        except (ImportError, ValueError):
            self.skipTest("PyGObject unavailable")
        # GSettings caches the backend for the lifetime of a process.
        subprocess.run([sys.executable, "-c", """
from pathlib import Path
from wallpaper_atlas.platforms.ubuntu.hotkey import WallpaperHotkey, Shortcut, LIST
from gi.repository import Gtk
a = WallpaperHotkey(Path("a"), "io.example.Atlas.a")
b = WallpaperHotkey(Path("b"), "io.example.Atlas.b")
s = Shortcut("Ctrl+Alt", "F9")
a.change(s)
assert Gtk.accelerator_parse(a.entry.get_string("binding"))[0]
assert WallpaperHotkey(Path("a"), "io.example.Atlas.a").shortcut == s
try:
    b.change(s)
except OSError:
    pass
else:
    raise AssertionError("overlapping shortcut accepted")
b.change(Shortcut("Ctrl+Alt", "A"))
a.change(None)
assert a.settings.get_strv(LIST) == [b.path]
"""], env=dict(os.environ, GSETTINGS_BACKEND="memory"), check=True)
