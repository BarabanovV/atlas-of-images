"""Offline checks for the Ubuntu gallery. Never use a real desktop entry or portal."""

import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase, skipUnless
from unittest.mock import Mock, call, patch

session = None
if sys.platform == "linux":
    try:
        from wallpaper_atlas.platforms.ubuntu import gallery_session as session
    except (ImportError, ValueError):
        pass


@skipUnless(session, "GTK bindings required")
class GallerySessionTests(TestCase):
    def test_shortcut_registers_the_dev_identity_on_a_dedicated_connection(self):
        folder = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(session.GLib, "get_user_data_dir", return_value=str(folder)))
        gio = self.enterContext(patch.object(session, "Gio"))
        bus = session.register_shortcut_bus(folder / "trial")
        self.assertIs(bus, gio.DBusConnection.new_for_address_sync.return_value)
        gio.bus_get_sync.assert_not_called()
        args = bus.call_sync.call_args.args
        self.assertEqual(args[2:4], ("org.freedesktop.host.portal.Registry", "Register"))
        self.assertEqual(args[4].unpack(), (session.APP_ID, {}))
        entry = folder / "applications" / f"{session.APP_ID}.desktop"
        self.assertIn("NoDisplay=true", entry.read_text())
        self.assertIn('"--shortcut"', entry.read_text())
        entry.write_text("Another launcher")
        with self.assertRaises(OSError):
            session.register_shortcut_bus(folder / "other")
        self.assertEqual(entry.read_text(), "Another launcher")

    @patch.dict(os.environ, {"WAYLAND_DISPLAY": "wayland-test"})
    def test_wayland_resolves_each_open_and_ignores_stale_pointer_coordinates(self):
        display, callback = Mock(), Mock()
        display.get_n_monitors.return_value = 2
        gtk = self.enterContext(patch.object(session, "Gtk"))
        timer = self.enterContext(patch.object(session.GLib, "timeout_add"))
        session.target_monitor(display, False, callback)
        callback.assert_called_once_with(display.get_primary_monitor.return_value)
        gtk.Window.assert_not_called()
        for monitor in (Mock(), Mock()):
            callback.reset_mock()
            display.get_monitor_at_window.return_value = monitor
            session.target_monitor(display, True, callback)
            callback.assert_not_called()
            self.assertFalse(timer.call_args.args[1]())
            callback.assert_called_once_with(monitor)
        probe = gtk.Window.return_value
        probe.set_default_size.assert_called_with(1, 1)
        probe.set_accept_focus.assert_called_with(False)
        probe.get_window.return_value.set_pass_through.assert_called_with(True)
        probe.get_window.return_value.set_opacity.assert_called_with(0)
        calls = probe.mock_calls
        self.assertLess(calls.index(call.get_window().set_opacity(0)), calls.index(call.show()))
        self.assertEqual(probe.destroy.call_count, 2)
        display.get_default_seat.assert_not_called()

    @patch.dict(os.environ, {"DISPLAY": ":1"})
    def test_card_has_a_user_timestamp_before_requesting_focus_on_xwayland(self):
        from gi.repository import GdkX11

        window = Mock()
        window.get_display.return_value = Mock(spec=GdkX11.X11Display)
        surface = window.get_window.return_value
        with patch.object(GdkX11, "x11_get_server_time", return_value=12345) as timestamp:
            session.prepare_card(window)
        window.set_skip_taskbar_hint.assert_called_once_with(True)
        self.assertLess(window.mock_calls.index(call.set_skip_taskbar_hint(True)),
                        window.mock_calls.index(call.realize()))
        window.realize.assert_called_once()
        timestamp.assert_called_once_with(surface)
        surface.set_user_time.assert_called_once_with(12345)
        window.present.assert_not_called()

    def test_center_in_offset_workarea(self):
        window, monitor = Mock(), Mock()
        window.get_size.return_value = 560, 440
        monitor.get_workarea.return_value = SimpleNamespace(x=-1920, y=100, width=1920, height=1040)
        session.center_card(window, monitor)
        window.move.assert_called_once_with(-1240, 400)
