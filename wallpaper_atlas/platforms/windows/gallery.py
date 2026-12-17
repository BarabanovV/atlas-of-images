"""Windows Forms and WebView2 host. All UI callbacks run on the STA."""

import ctypes
import json
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
from queue import Empty, SimpleQueue
import sys
import webbrowser
from urllib.parse import urlsplit

from ... import APP_NAME, collection
from ...gallery_controller import GalleryController, document
from ..shortcut import KEYS, MODIFIERS, Shortcut
from . import startup
from .hotkey import WallpaperHotkey
from .monitors import foreground_work_area
from .session import enable_dpi, set_app_identity
from .tray import WindowsTray
from .wallpaper import set_wallpaper
from .workspaces import WorkspaceWatcher


ORIGIN = "https://atlas.invalid/"


class WindowTimers:
    """A WinForms timer continues to tick inside a native system menu."""

    def __init__(self):
        from System.Windows.Forms import Timer
        self.timers = set()
        self.pending = SimpleQueue()
        self.pump = Timer()
        self.pump.Interval = 40
        self.pump.Tick += self.drain
        self.pump.Start()

    def drain(self, *_):
        while True:
            try:
                callback, args = self.pending.get_nowait()
            except Empty:
                break
            try:
                callback(*args)
            except Exception:
                logging.exception("Gallery callback failed")

    def after(self, delay, callback):
        from System.Windows.Forms import Timer
        timer = Timer()
        timer.Interval = max(1, delay)

        def run(*_):
            self.after_cancel(timer)
            callback()

        timer.Tick += run
        self.timers.add(timer)
        timer.Start()
        return timer

    def after_cancel(self, timer):
        if timer in self.timers:
            self.timers.remove(timer)
            timer.Dispose()

    def grab_current(self):
        return None

    def close(self):
        self.pump.Dispose()
        for timer in list(self.timers):
            self.after_cancel(timer)


class WindowsGallery(GalleryController):
    def __init__(self, directory):
        from Microsoft.Web.WebView2.WinForms import WebView2, CoreWebView2CreationProperties
        from System.Windows.Forms import Form, DockStyle, FormStartPosition, Screen
        from System.Drawing import Icon, Size

        super().__init__(directory, set_wallpaper)
        self.root = WindowTimers()
        self.later = self.root.after
        self.cancel = self.root.after_cancel
        self.window = Form()
        self.window.Text = APP_NAME
        self.window.Icon = Icon.ExtractAssociatedIcon(sys.executable)
        area = Screen.PrimaryScreen.WorkingArea
        self.window.StartPosition = FormStartPosition.CenterScreen
        self.window.Size = Size(min(area.Width, max(960, round(area.Width*.75))),
                                min(area.Height, max(650, round(area.Height*.75))))
        self.window.MinimumSize = Size(680, 500)
        self.window.FormClosing += self.hide
        self.view = WebView2()
        props = CoreWebView2CreationProperties()
        props.UserDataFolder = str(directory / "WebView2")
        self.view.CreationProperties = props
        self.view.Dock = DockStyle.Fill
        self.window.Controls.Add(self.view)
        self.view.CoreWebView2InitializationCompleted += self.loaded
        self.tray = WindowsTray(self)
        self.shortcut = WallpaperHotkey(self.root, self.toggle_info)
        saved = self.model.library.preference("wallpaper_hotkey")
        if saved:
            try:
                self.shortcut.change(Shortcut.parse(saved))
            except OSError:
                logging.warning("Global shortcut unavailable")
        self.watcher = WorkspaceWatcher(self)
        self.initialize()

    def startup_enabled(self):
        return startup.packaged_startup() if startup.is_packaged() else startup.startup_enabled()

    def change_startup(self, enabled):
        startup.set_startup(self.directory, enabled)

    def start_shortcut(self, key=None):
        value = Shortcut.parse(key)
        if key and not value:
            raise ValueError("Invalid shortcut")
        try:
            self.shortcut.change(value, lambda text: self.model.library.set_preference("wallpaper_hotkey", text))
        finally:
            self.shortcut_changed()

    def unbind(self):
        self.start_shortcut()

    def shortcut_changed(self):
        self.send("shortcut", trigger=str(self.shortcut.shortcut or ""), pending=False)

    def dispatch(self, callback, *args):
        if not self.closing:
            self.root.pending.put((callback, args))

    def loaded(self, sender, event):
        if not event.IsSuccess:
            logging.error("WebView2 initialization failed: %s", event.InitializationException)
            self.quit()
            return
        from Microsoft.Web.WebView2.Core import CoreWebView2WebResourceContext
        core = self.view.CoreWebView2
        core.Settings.AreDevToolsEnabled = False
        core.Settings.AreDefaultContextMenusEnabled = False
        core.Settings.AreHostObjectsAllowed = False
        core.Settings.IsStatusBarEnabled = False
        core.AddWebResourceRequestedFilter("*", CoreWebView2WebResourceContext.All)
        core.WebResourceRequested += self.resource
        core.WebMessageReceived += self.message
        core.NewWindowRequested += self.link
        core.NavigationStarting += self.navigation
        core.NavigationCompleted += self.navigation_finished
        logging.info("WebView2 initialized")
        self.dispatch(self.reload)

    def navigation_finished(self, sender, event):
        if not event.IsSuccess:
            logging.warning("Gallery navigation failed: %s", event.WebErrorStatus)
        else:
            logging.info("Gallery navigation complete")

    def navigation(self, sender, event):
        event.Cancel = event.Uri != ORIGIN

    def link(self, sender, event):
        event.Handled = True
        if event.IsUserInitiated and self.external(event.Uri):
            webbrowser.open(event.Uri)

    def reload(self):
        if self.view.CoreWebView2:
            self.ready = False
            logging.info("Opening gallery document")
            self.view.CoreWebView2.Navigate(ORIGIN)
            self.later(18000, self.recover_navigation)

    def recover_navigation(self):
        if not self.ready and not self.closing:
            logging.warning("Gallery did not signal readiness, retrying navigation once")
            self.view.CoreWebView2.Navigate(ORIGIN)

    def evaluate(self, script):
        self.view.CoreWebView2.ExecuteScriptAsync(script)

    def message(self, sender, event):
        if event.Source == ORIGIN:
            try:
                self.handle(json.loads(event.TryGetWebMessageAsString()))
            except Exception:
                logging.exception("Gallery command failed")
                self.send("error")

    def resource(self, sender, event):
        from System.IO import MemoryStream
        from System import Array, Byte
        url = event.Request.Uri
        hold = event.GetDeferral()

        def respond(data=b"", kind="image/jpeg"):
            try:
                status, reason = (200, "OK") if data else (404, "Not Found")
                stream = MemoryStream(Array[Byte](data))
                event.Response = sender.Environment.CreateWebResourceResponse(
                    stream, status, reason, "Content-Type: " + kind + "\r\nCache-Control: no-store")
            finally:
                hold.Complete()

        if url == ORIGIN:
            try:
                html = document(self.model, windows=True, startup=self.startup_enabled(),
                                modifiers=MODIFIERS, letters=KEYS)
            except Exception:
                logging.exception("Could not build gallery document")
                respond()
                return
            logging.info("Serving gallery document")
            respond(html.encode("utf-8"), "text/html; charset=utf-8")
        elif url.startswith(ORIGIN):
            parts = urlsplit(url).path.strip("/").split("/")
            if len(parts) == 2 and parts[1].isdecimal():
                self.image_request(parts[0], int(parts[1]), respond)
            else:
                respond()
        else:
            respond()

    def show_window(self):
        from System.Windows.Forms import FormWindowState
        self.window.Show()
        if self.window.WindowState == FormWindowState.Minimized:
            self.window.WindowState = FormWindowState.Normal
        self.window.Activate()
        if not self.view.CoreWebView2:
            self.view.EnsureCoreWebView2Async(None)

    def hide(self, sender, event):
        from System.Windows.Forms import CloseReason
        if not self.closing and event.CloseReason == CloseReason.UserClosing and self.tray.ready.is_set():
            event.Cancel = True
            self.window.Hide()
        elif not self.closing:
            self.quit()

    def toggle_info(self):
        if self.info:
            self.info.Close()
        else:
            self.show_wallpaper_info()

    def show_wallpaper_info(self):
        if self.applied_id is None:
            return
        if self.info:
            self.info.Activate()
            return
        from System.Windows.Forms import Form, RichTextBox, DockStyle, FormStartPosition, BorderStyle
        from System.Drawing import Color, Font, Point, Size
        self.info = form = Form()
        form.Icon = self.window.Icon
        form.ShowInTaskbar = False
        form.FormClosed += self.clear_card
        self.article = RichTextBox()
        self.article.Dock = DockStyle.Fill
        self.article.ReadOnly = True
        self.article.BorderStyle = getattr(BorderStyle, "None")
        self.article.BackColor = Color.FromArgb(255, 252, 246)
        self.article.Font = Font("Segoe UI", 11.0)
        self.article.LinkClicked += self.open_card_link
        form.Controls.Add(self.article)
        self.fill_info()
        area = foreground_work_area(self.model.library.preference("follow_pointer") == "1")
        if area:
            x, y, w, h = area
            factor = self.window.DeviceDpi / 96
            form.StartPosition = FormStartPosition.Manual
            form.Size = Size(round(min(.85*w, 560*factor)), round(min(.8*h, 385*factor)))
            form.Location = Point(x + (w-form.Width)//2, y + (h-form.Height)//2)
        form.Show()
        form.Activate()

    def open_card_link(self, sender, event):
        if self.external(event.LinkText):
            webbrowser.open(event.LinkText)

    def clear_card(self, *_):
        self.info = None

    def fill_info(self):
        from System.Drawing import Color, Font
        work = collection.as_image(self.model.rows[self.applied_id], self.model.language)
        self.info.Text = self.strings["tray_about"]
        article = self.article
        article.Text = "\n\n".join(filter(None, (work.title, " · ".join(filter(None, (work.creator, work.date))),
                                                    work.description, work.rights, work.page_url)))
        article.Select(0, len(work.title))
        article.SelectionFont = Font("Georgia", 17.0)
        article.SelectionColor = Color.FromArgb(98, 45, 59)
        article.Select(0, 0)
        article.ScrollToCaret()

    def quit(self):
        if self.closing:
            return
        if self.busy:
            self.stop.set()
            self.later(200, self.quit)
            return
        from System.Windows.Forms import Application
        self.shortcut.close()
        self.shutdown()
        self.root.close()
        self.window.Dispose()
        Application.ExitThread()


def run(directory, hidden):
    from ...desktop import enable_first_login, new_install

    directory.mkdir(parents=True, exist_ok=True)
    log = RotatingFileHandler(directory / "atlas.log", maxBytes=256 * 1024, backupCount=1, encoding="utf-8")
    logging.basicConfig(handlers=[log], level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    enable_dpi()
    set_app_identity()
    if ctypes.windll.ole32.OleInitialize(None) < 0:
        raise OSError("A Windows STA is required")
    try:
        import clr
        clr.AddReference("System.Drawing")
        clr.AddReference("System.Windows.Forms")
        for assembly in ("Core", "WinForms"):
            path = Path(sys._MEIPASS) / f"Microsoft.Web.WebView2.{assembly}.dll"
            clr.AddReference(str(path))
        from System.Windows.Forms import Application
        Application.EnableVisualStyles()
        if new_install(directory, hidden):
            enable_first_login(directory, ubuntu_session=None)
        client = WindowsGallery(directory)
        if not hidden:
            client.show_window()
        else:
            client.later(3500, lambda: None if client.tray.ready.is_set() else client.show_window())
        Application.Run()
    except Exception:
        logging.exception("Windows gallery failed")
        raise
    finally:
        ctypes.windll.ole32.OleUninitialize()
