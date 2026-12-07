import sys
from unittest import TestCase, skipUnless
from unittest.mock import Mock, patch
from types import SimpleNamespace

if sys.platform == "linux":
    try:
        from wallpaper_atlas.platforms.ubuntu import portal
    except ImportError:
        portal = None
else:
    portal = None


@skipUnless(portal, "GNOME portal bindings required")
class PortalTests(TestCase):
    def setUp(self):
        self.bus = Mock()
        self.bus.call_sync.side_effect = [
            portal.GLib.Variant("(o)", (path,)) for path in ("/create", "/bind", "/retry", "/bind2")
        ]
        self.desktop = SimpleNamespace(directory=None, strings={"tray_about": "About this image"},
                                       preference=Mock(), switch_images=())
        self.activate = Mock()
        self.enterContext(patch.object(portal.Gio, "bus_get_sync", return_value=self.bus))
        self.library = self.enterContext(patch.object(portal, "Library")).return_value
        self.library.preference.return_value = None
        self.settings = portal.ShortcutSettings(self.desktop, self.activate)
        self.addCleanup(self.settings.close)

    def reply(self, path, code=0, **data):
        params = Mock()
        params.unpack.return_value = code, data
        self.settings.portal.response(None, None, path, None, None, params)

    def test_opt_in_actual_trigger_activation_and_disable(self):
        self.bus.call_sync.assert_not_called()
        self.settings.enable()
        self.reply("/unrelated", session_handle="/wrong")
        self.assertIsNone(self.settings.portal.session)
        self.reply("/create", session_handle="/active")
        request = self.bus.call_sync.call_args.args[4].unpack()
        self.assertEqual(request[1][0][1]["preferred_trigger"], "CTRL+SHIFT+i")
        self.desktop.preference.assert_not_called()
        self.reply("/bind", shortcuts=[("about-image", {"trigger_description": "Alt+F8"})])
        self.assertEqual(self.settings.portal.trigger, "Alt+F8")
        self.desktop.preference.assert_called_once_with("portal_shortcut", "1")
        def emit(session, action):
            params = portal.GLib.Variant("(osta{sv})", (session, action, 1, {}))
            self.settings.portal.activated(None, None, None, None, None, params)
        emit("/other", "about-image")
        emit("/active", "unrelated")
        self.activate.assert_not_called()
        emit("/active", "about-image")
        self.settings.portal.stop()
        emit("/active", "about-image")
        self.activate.assert_called_once_with()
        self.desktop.preference.assert_called_with("portal_shortcut", "0")
        self.bus.call.assert_called_once()

    def test_cancel_and_retry_without_stale_response(self):
        self.settings.enable()
        self.reply("/create", session_handle="/first")
        self.reply("/bind", 1)
        self.assertFalse(self.settings.portal.pending)
        self.assertFalse(self.settings.portal.failed)
        self.settings.enable()
        self.reply("/bind", shortcuts=[("about-image", {"trigger_description": "Old"})])
        self.assertFalse(self.settings.portal.trigger)
        self.reply("/retry", session_handle="/second")
        self.reply("/bind2", shortcuts=[])
        self.assertFalse(self.settings.portal.trigger)
        self.desktop.preference.assert_not_called()

    def test_restart_and_unavailable_portal_preserve_opt_in(self):
        self.library.preference.return_value = "1"
        self.bus.call_sync.side_effect = portal.GLib.Error("unavailable")
        with self.assertLogs(level="WARNING"):
            settings = portal.ShortcutSettings(self.desktop, self.activate)
        self.assertTrue(settings.portal.failed)
        self.assertFalse(settings.portal.pending)
        self.desktop.preference.assert_not_called()
        settings.close()
        settings.close()
        self.assertEqual(self.bus.signal_unsubscribe.call_count, 4)
