import ctypes
import sys
import unittest
from unittest.mock import patch

from wallpaper_atlas.platforms.windows import wallpaper as win


@unittest.skipUnless(sys.platform == "win32", "Windows wallpaper COM interface")
class WindowsMonitorTests(unittest.TestCase):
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

    def test_real_errors_still_propagate(self):
        for results, active in (([(3840, 2160), -2147467259], 2), ([-2147467259], 1),
                                ([(3840, 2160), -2147024891], 1)):
            with self.assertRaises(OSError):
                self.enumerate(results, active)
