import ctypes
from contextlib import nullcontext
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from PIL import Image

from wallpaper_atlas.platforms.windows import wallpaper as win
from wallpaper_atlas.platforms.windows.monitors import _work_area, card_geometry


class CardPlacementTests(unittest.TestCase):
    def test_card_dimensions_follow_monitor_dpi(self):
        self.assertEqual(card_geometry((0, 0, 3840, 2160), 144), "810x585+1515+787")
        self.assertEqual(card_geometry((3840, 563, 1920, 1080), 96), "540x390+4530+908")
        self.assertEqual(card_geometry((-1920, -120, 1920, 1040), 96), "540x390+-1230+205")

    def test_moved_card_clamps_to_work_area(self):
        area = (-800, 0, 800, 600)
        self.assertEqual(card_geometry(area, 192, (-350, 500)), "680x480+-712+24")
        self.assertEqual(card_geometry(area, 96, (-760, 80)), "540x390+-760+80")

    def setUp(self):
        self.user = Mock()
        self.user.GetForegroundWindow.return_value = 10
        self.user.MonitorFromWindow.return_value = 1
        self.user.MonitorFromPoint.return_value = 2
        self.user.GetMonitorInfoW.side_effect = self.read_area
        self.window_class("TkTopLevel")

    def window_class(self, name):
        def read_name(hwnd, buffer, length):
            buffer.value = name
            return len(name)
        self.user.GetClassNameW.side_effect = read_name

    @staticmethod
    def read_area(monitor, info):
        work = info._obj.work
        work.left, work.top, work.right, work.bottom = (
            (-1920, -120, 0, 920) if monitor == 1 else (0, 0, 3840, 2100))
        return True

    def test_foreground_beats_pointer_and_keeps_negative_coordinates(self):
        self.assertEqual(_work_area(self.user), (-1920, -120, 1920, 1040))
        self.user.GetCursorPos.assert_not_called()

    def test_follow_pointer_wins_even_with_an_active_window_elsewhere(self):
        self.assertEqual(_work_area(self.user, True), (0, 0, 3840, 2100))
        self.user.GetForegroundWindow.assert_not_called()
        self.user.GetCursorPos.return_value = False
        self.assertEqual(_work_area(self.user, True), (-1920, -120, 1920, 1040))

    def test_desktop_and_taskbar_use_pointer(self):
        for name in ("Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd"):
            self.window_class(name)
            self.assertEqual(_work_area(self.user), (0, 0, 3840, 2100))
        self.user.MonitorFromWindow.assert_not_called()

    def test_display_disappears_or_pointer_is_unavailable(self):
        self.user.MonitorFromWindow.return_value = None
        self.assertEqual(_work_area(self.user), (0, 0, 3840, 2100))
        self.user.GetForegroundWindow.return_value = None
        self.user.GetCursorPos.return_value = False
        self.assertIsNone(_work_area(self.user))


@unittest.skipUnless(sys.platform == "win32", "Windows wallpaper COM interface")
class WindowsMonitorTests(unittest.TestCase):
    def test_ctrl_shift_i_routes_to_toggle_on_every_activation(self):
        from wallpaper_atlas.desktop import Desktop
        from wallpaper_atlas.platforms.windows.hotkey import WallpaperHotkey, MOD_NOREPEAT

        app = Mock()
        with patch.object(WallpaperHotkey, "call", return_value=(True, 0)) as api:
            Desktop.bind_windows_hotkey(app, "Ctrl+Shift+I")
            hotkey = app.wallpaper_hotkey
            try:
                api.assert_called_once_with(hotkey.register, hotkey.registration,
                                            MOD_NOREPEAT | 6, ord("I"))
                app.root.grab_current.return_value = None
                for count in (1, 2, 3):
                    hotkey.pressed.put(hotkey.registration)
                    hotkey.poll()
                    self.assertEqual(app.toggle_wallpaper_info.call_count, count)
                app.show_wallpaper_info.assert_not_called()
            finally:
                hotkey.close()

    def enumerate(self, results, active):
        names = [ctypes.create_unicode_buffer(str(i)) for i in range(len(results))]

        def call(method, result, types, *args):
            if method == 6:
                args[0]._obj.value = len(results)
            elif method == 5:
                args[1]._obj.value = ctypes.addressof(names[args[0]])
            elif method == 7:
                value = results[int(args[0])]
                if isinstance(value, tuple):
                    args[1]._obj.right, args[1]._obj.bottom = value
                elif value == 1:
                    return 1
                else:
                    raise ctypes.WinError(value)
            else:
                self.fail(method)
            return 0

        with patch.object(ctypes.windll.ole32, "CoTaskMemFree") as free, \
                patch.object(win, "_active_monitor_count", return_value=active):
            rows = list(win.monitors(call))
            self.assertEqual(free.call_count, len(results))
            return rows

    def test_remembered_monitor_before_or_after_active(self):
        for error in (1, -2147467259):
            self.assertEqual(self.enumerate([error, (3840, 2160)], 1), [("1", (3840, 2160))])
            self.assertEqual(self.enumerate([(3840, 2160), error], 1), [("0", (3840, 2160))])

    def test_extended_desktop(self):
        self.assertEqual(len(self.enumerate([(3840, 2160), (1920, 1080)], 2)), 2)

    def test_disconnect_during_render_and_reconnect_on_next_rotation(self):
        one = [("primary", (64, 36))]
        both = one + [("secondary", (32, 24))]
        api = Mock()
        with TemporaryDirectory() as root, \
                patch.object(win, "desktop_wallpaper", return_value=nullcontext(api)), \
                patch.object(win, "monitors", side_effect=[both, one, one, one, both, both]), \
                patch.object(win, "_active_monitor_count", side_effect=[2, 1, 1, 1, 2, 2]), \
                patch.object(win, "is_packaged", return_value=True), \
                patch.object(win.time, "sleep") as sleep:
            path = Path(root) / "cache" / "art.png"
            path.parent.mkdir()
            Image.new("RGB", (20, 30)).save(path)
            win.set_wallpaper(path)
            sleep.assert_called_once()
            win.set_wallpaper(path)
            writes = [c.args for c in api.call_args_list if c.args[0] == 3]
            self.assertEqual([w[3] for w in writes], ["primary", "primary", "secondary"])
            for write, expected in zip(writes, one + both):
                with Image.open(write[4]) as output:
                    self.assertEqual(output.size, expected[1])

    def test_transient_failure_retries_but_access_denied_does_not(self):
        with patch.object(win.time, "sleep"), patch.object(win, "_apply_once") as apply:
            apply.side_effect = [ctypes.WinError(-2147467259), None]
            win.set_wallpaper(Path("art.png"))
            self.assertEqual(apply.call_count, 2)
            apply.reset_mock()
            apply.side_effect = ctypes.WinError(-2147024891)
            with self.assertRaises(OSError):
                win.set_wallpaper(Path("art.png"))
            apply.assert_called_once()

    def test_missing_active_output_has_bounded_retries(self):
        with patch.object(win, "desktop_wallpaper", return_value=nullcontext(Mock())), \
                patch.object(win, "monitors", return_value=[("primary", (64, 36))]), \
                patch.object(win, "_active_monitor_count", return_value=2), \
                patch.object(win.time, "sleep") as sleep:
            with self.assertRaises(win._LayoutChanged):
                win.set_wallpaper(Path("art.png"))
            self.assertEqual(sleep.call_count, 3)

    def test_real_errors_still_propagate(self):
        for results, active in (([(3840, 2160), -2147467259], 2), ([-2147467259], 1),
                                ([(3840, 2160), -2147024891], 1)):
            with self.assertRaises(OSError):
                self.enumerate(results, active)
