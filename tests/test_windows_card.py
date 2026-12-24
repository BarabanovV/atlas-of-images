"""Exercise the actual Ctrl+Shift+I callback on every Windows display."""

import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch


@unittest.skipUnless(sys.platform == "win32", "Windows Forms")
class ReadingCardTests(unittest.TestCase):
    def test_monitor_disclosure_and_refresh(self):
        from wallpaper_atlas.platforms.windows.session import enable_dpi
        enable_dpi()
        import clr
        clr.AddReference("System.Drawing")
        clr.AddReference("System.Windows.Forms")
        from System.Windows.Forms import Application, Screen
        from System.Drawing import Point
        from wallpaper_atlas.platforms.windows.gallery import WindowsGallery
        from wallpaper_atlas.platforms.windows.monitors import card_display

        app = WindowsGallery.__new__(WindowsGallery)
        app.info = None
        app.window = SimpleNamespace(Icon=None)
        row = dict(source="cleveland", record_id="1", title={"original": {"text": "Still Life & Fruit"}},
                   creators=["Juan de Zurbarán"], creation_date="1639–1640",
                   description={"original": {"text": "Рядом с горкой фруктов примостился щегол."}},
                   holding_institution="Museum", record_url="https://example.org/work",
                   image=dict(url="https://example.org/image", rights={
                       "status": "CC0-1.0", "terms_url": "https://creativecommons.org/publicdomain/zero/1.0/"}))
        long_row = dict(row, title={"original": {"text": "Landscape " * 8}},
                        description={"original": {"text": "An extended museum description. " * 150}})
        app.model = SimpleNamespace(rows={1: row, 2: long_row}, library=Mock(), language="ru")
        app.model.library.preference.return_value = "1"
        for screen in Screen.AllScreens:
            rect = screen.WorkingArea
            area = rect.X, rect.Y, rect.Width, rect.Height
            app.model.current = 1
            with patch("wallpaper_atlas.platforms.windows.gallery.foreground_work_area",
                       return_value=area) as target:
                app.toggle_info()
                target.assert_called_once_with(True)
            form, card = app.info, app.card
            try:
                Application.DoEvents()
                monitor, dpi = card_display(form.Handle.ToInt64())
                self.assertEqual(area, monitor)
                self.assertTrue(rect.Contains(form.Bounds))
                self.assertEqual(form.Width, min(round(565*dpi/96), round(.85*rect.Width)))
                self.assertEqual(card.title.Font.Size, round(28*dpi/96))
                self.assertFalse(card.credit.Visible)
                self.assertFalse(card.source.Visible)
                self.assertIn("Источник и лицензия", card.toggle.Text)
                short_height = form.Height
                card.toggle.PerformClick()
                self.assertTrue(card.credit.Visible and card.source.Visible and card.terms.Visible)
                self.assertIn("Museum", card.credit.Text)
                self.assertNotIn("https:", card.credit.Text)
                self.assertGreaterEqual(form.Height, short_height)
                with patch("webbrowser.open") as opened:
                    card.open_link(card.source, None)
                    opened.assert_called_once_with(row["record_url"])
                    card.open_link(card.terms, None)
                    opened.assert_called_with(row["image"]["rights"]["terms_url"])
                app.model.current = 2
                app.fill_info()
                Application.DoEvents()
                self.assertFalse(card.credit.Visible)
                self.assertTrue(card.body.VerticalScroll.Visible)
                self.assertEqual(card.body.AutoScrollPosition.Y, 0)
                self.assertFalse(card.body.HorizontalScroll.Visible)
                self.assertLessEqual(form.Height, round(.8*rect.Height))
                self.assertTrue(rect.Contains(form.Bounds))
                card.toggle.PerformClick()
                self.assertTrue(card.credit.Visible)
                self.assertLess(card.body.AutoScrollPosition.Y, 0)
                self.assertFalse(card.body.HorizontalScroll.Visible)
                app.model.current = 1
                app.fill_info()
                Application.DoEvents()
                self.assertEqual(form.Height, short_height)
                self.assertFalse(card.body.VerticalScroll.Visible)
                for other in Screen.AllScreens:
                    work = other.WorkingArea
                    form.Location = Point(work.X + 20, work.Y + 20)
                    Application.DoEvents()
                    _, moved_dpi = card_display(form.Handle.ToInt64())
                    self.assertEqual(card.dpi, moved_dpi)
                    self.assertTrue(work.Contains(form.Bounds))
                app.toggle_info()
                self.assertIsNone(app.info)
            finally:
                if not form.IsDisposed:
                    form.Close()

            app.model.current = 2
            with patch("wallpaper_atlas.platforms.windows.gallery.foreground_work_area", return_value=area):
                app.toggle_info()
            try:
                Application.DoEvents()
                self.assertEqual(app.card.body.AutoScrollPosition.Y, 0)
                self.assertTrue(app.card.body.VerticalScroll.Visible)
                from System.Windows.Forms import KeyEventArgs, Keys
                app.card.on_key(None, KeyEventArgs(Keys.Escape))
                self.assertIsNone(app.info)
            finally:
                if app.info:
                    app.info.Close()
