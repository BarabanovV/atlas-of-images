"""Expose the active Tk window and rotation controls through Ubuntu AppIndicators."""

from pathlib import Path
from threading import Event

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("AyatanaAppIndicator3", "0.1")
from gi.repository import AyatanaAppIndicator3 as Indicator, Gtk

from ... import APP_NAME
from .startup import profile_id


class UbuntuTray:
    def __init__(self, desktop):
        if not Gtk.init_check()[0]:
            raise OSError("No GTK display available")
        self.desktop = desktop
        self.ready = Event()
        icon = Path(__file__).resolve().parents[2] / "assets" / "atlas-icon.png"
        self.indicator = Indicator.Indicator.new(
            "atlas-" + profile_id(desktop.directory), str(icon),
            Indicator.IndicatorCategory.APPLICATION_STATUS)
        self.indicator.set_title(APP_NAME)
        self.indicator.connect("connection-changed", self.connection_changed)
        self.menu = Gtk.Menu()
        self.items = {}
        for key, command in (("tray_open", desktop.show_window), ("tray_next", desktop.next_wallpaper),
                             ("tray_about", desktop.show_wallpaper_info), ("favorite", desktop.favorite_wallpaper),
                             ("exclude", desktop.exclude_wallpaper),
                             ("auto_start", desktop.toggle_rotation),
                             ("tray_quit", desktop.quit)):
            if key in ("auto_start", "tray_quit"):
                self.menu.append(Gtk.SeparatorMenuItem())
            item = Gtk.MenuItem()
            item.connect("activate", self.activate, command)
            self.items[key] = item
            self.menu.append(item)
        self.update()
        self.menu.show_all()
        self.indicator.set_menu(self.menu)
        self.indicator.set_status(Indicator.IndicatorStatus.ACTIVE)

    def activate(self, item, command):
        if self.desktop.root.grab_current() is None:
            self.desktop.root.after_idle(command)

    def connection_changed(self, indicator, connected):
        if connected:
            self.ready.set()
        elif self.ready.is_set():
            self.ready.clear()
            if self.desktop.root.state() == "withdrawn":
                self.desktop.show_window()

    def update(self):
        for key, item in self.items.items():
            label = "auto_stop" if key == "auto_start" and self.desktop.auto else key
            item.set_label(self.desktop.favorite_label(self.desktop.applied_id) if key == "favorite"
                           else self.desktop.strings[label])
        self.items["favorite"].set_sensitive(self.desktop.applied_id is not None and not self.desktop.busy)
        self.items["tray_next"].set_sensitive(not self.desktop.busy)
        self.items["exclude"].set_sensitive(self.desktop.applied_id is not None and not self.desktop.busy)
        self.items["tray_about"].set_sensitive(self.desktop.applied_id is not None)

    def stop(self):
        self.ready.clear()
        self.indicator.set_status(Indicator.IndicatorStatus.PASSIVE)
