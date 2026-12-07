from queue import Empty, SimpleQueue
from threading import Event, Thread

from ... import APP_NAME
from ...branding import icon_image


class WindowsTray:
    def __init__(self, desktop):
        import pystray

        self.desktop = desktop
        self.commands = SimpleQueue()
        self.ready = Event()
        self.menu = pystray.Menu
        self.item = pystray.MenuItem
        self.icon = pystray.Icon("WallpaperAtlas", icon_image(), APP_NAME, self.items())
        self.thread = Thread(target=self.icon.run, kwargs={"setup": self.show}, daemon=True)
        self.thread.start()
        desktop.root.after(100, self.poll)

    def show(self, icon):
        icon.visible = True
        self.ready.set()

    def items(self):
        strings = self.desktop.strings
        return self.menu(
            self.item(strings["tray_open"], lambda: self.commands.put("open"), default=True),
            self.item(strings["tray_next"], lambda: self.commands.put("next"),
                      enabled=lambda _: not self.desktop.busy),
            self.item(self.desktop.favorite_label(self.desktop.applied_id), lambda: self.commands.put("favorite"),
                      enabled=lambda _: self.desktop.applied_id is not None and not self.desktop.busy),
            self.item(strings["exclude"], lambda: self.commands.put("exclude"),
                      enabled=lambda _: not self.desktop.busy),
            self.item(strings["tray_about"], lambda: self.commands.put("about")),
            self.menu.SEPARATOR,
            self.item(strings["auto_stop" if self.desktop.auto else "auto_start"],
                      lambda: self.commands.put("toggle")),
            self.menu.SEPARATOR,
            self.item(strings["tray_quit"], lambda: self.commands.put("quit")),
        )

    def update(self):
        self.icon.menu = self.items()

    def poll(self):
        while True:
            try:
                action = self.commands.get_nowait()
            except Empty:
                break
            if action == "quit":
                self.desktop.quit()
                return
            if self.desktop.root.grab_current() is not None:
                continue
            if action == "open":
                self.desktop.show_window()
            elif action == "next":
                self.desktop.next_wallpaper()
            elif action == "favorite":
                self.desktop.favorite_wallpaper()
            elif action == "exclude":
                self.desktop.exclude_wallpaper()
            elif action == "about":
                self.desktop.show_wallpaper_info()
            elif action == "toggle":
                self.desktop.toggle_rotation()
        self.desktop.root.after(100, self.poll)

    def stop(self):
        self.icon.stop()
