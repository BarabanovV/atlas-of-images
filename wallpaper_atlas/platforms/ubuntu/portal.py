"""Global shortcut for the confined desktop client."""

from contextlib import closing
import logging
import re
import sqlite3
import tkinter as tk
from tkinter import ttk
from uuid import uuid4

from gi.repository import Gio, GLib

from ...library import Library
from ...widgets import switch


SERVICE = "org.freedesktop.portal.Desktop"
PATH = "/org/freedesktop/portal/desktop"
INTERFACE = "org.freedesktop.portal.GlobalShortcuts"
REQUEST = "org.freedesktop.portal.Request"
SESSION = "org.freedesktop.portal.Session"
ACTION = "about-image"


def token():
    return "atlas_" + uuid4().hex


def trigger_label(description):
    # GNOME may return a translated sentence ending in a GTK accelerator.
    match = re.search(r"(?:<\w+>)+\w+$", description)
    if not match:
        return description
    from .hotkey import Gtk
    key, modifiers = Gtk.accelerator_parse(match.group())
    return Gtk.accelerator_get_label(key, modifiers) if key else description


class PortalShortcut:
    def __init__(self, bus, activate, changed):
        self.bus = bus
        self.activate = activate
        self.changed = changed
        self.session = self.request = None
        self.trigger = ""
        self.pending = self.failed = False
        self.subscriptions = [
            bus.signal_subscribe(SERVICE, interface, signal, path, None,
                                 Gio.DBusSignalFlags.NONE, callback)
            for interface, signal, path, callback in (
                (REQUEST, "Response", None, self.response),
                (SESSION, "Closed", None, self.closed),
                (INTERFACE, "Activated", PATH, self.activated),
                (INTERFACE, "ShortcutsChanged", PATH, self.shortcuts_changed),
            )
        ]

    def start(self, description):
        if self.pending or self.trigger:
            return
        self.description = description
        self.failed = False
        self.pending = True
        self.changed()
        self.send("CreateSession", "(a{sv})", (), {"session_handle_token": GLib.Variant("s", token())})

    def send(self, method, signature, args, options=None):
        options = dict(options or {}, handle_token=GLib.Variant("s", token()))
        self.method = method
        try:
            # The method returns only a request path. Permission is resolved by Response.
            result = self.bus.call_sync(SERVICE, PATH, INTERFACE, method,
                                        GLib.Variant(signature, (*args, options)), None,
                                        Gio.DBusCallFlags.NONE, 2000, None)
            self.request, = result.unpack()
        except GLib.Error:
            logging.warning("Shortcut portal call failed: %s", method, exc_info=True)
            self.stop(failed=True)

    def response(self, bus, sender, path, interface, signal, parameters):
        if not self.request or path != self.request:
            return
        self.request = None
        code, result = parameters.unpack()
        if code:
            self.stop(failed=code != 1)
            return
        if self.method == "CreateSession":
            self.session = result.get("session_handle")
            if not self.session:
                self.stop(failed=True)
            else:
                self.bind()
        else:
            self.update(result.get("shortcuts", ()))

    def bind(self):
        props = {"description": GLib.Variant("s", self.description),
                 "preferred_trigger": GLib.Variant("s", "CTRL+SHIFT+i")}
        self.send("BindShortcuts", "(oa(sa{sv})sa{sv})", (self.session, [(ACTION, props)], ""))

    def update(self, shortcuts):
        self.pending = False
        self.trigger = next((props.get("trigger_description", "") for key, props in shortcuts
                             if key == ACTION), "")
        if self.trigger:
            self.changed()
        else:
            self.stop()

    def activated(self, bus, sender, path, interface, signal, parameters):
        session, key, *_ = parameters.unpack()
        if self.trigger and session == self.session and key == ACTION:
            self.activate()

    def shortcuts_changed(self, bus, sender, path, interface, signal, parameters):
        session, shortcuts = parameters.unpack()
        if session == self.session and not self.pending:
            self.update(shortcuts)

    def closed(self, bus, sender, path, interface, signal, parameters):
        if path == self.session:
            self.session = None
            self.stop()

    def stop(self, *, failed=False, notify=True):
        for path, interface in ((self.request, REQUEST), (self.session, SESSION)):
            if path:
                self.bus.call(SERVICE, path, interface, "Close", None, None,
                              Gio.DBusCallFlags.NONE, 2000, None, None)
        self.session = self.request = None
        self.trigger = ""
        self.pending = False
        self.failed = failed
        if notify:
            self.changed()

    def close(self):
        self.stop(notify=False)
        for subscription in self.subscriptions:
            self.bus.signal_unsubscribe(subscription)
        self.subscriptions.clear()


class ShortcutSettings:
    def __init__(self, desktop, activate):
        self.desktop = desktop
        self.activate = activate
        self.portal = None
        self.control = None
        self.error = None
        with closing(Library(desktop.directory)) as library:
            self.enabled = library.preference("portal_shortcut") == "1"
        if self.enabled:
            self.enable()

    def add_controls(self, sheet):
        row = ttk.Frame(sheet)
        row.grid(row=3, columnspan=2, sticky="ew", pady=5)
        self.value = tk.BooleanVar(row)
        self.control = switch(row, self.desktop.switch_images, variable=self.value, command=self.toggle)
        self.control.pack(anchor="w")
        self.status = ttk.Label(row, style="Hint.TLabel", wraplength=360)
        self.status.pack(anchor="w")

    def enable(self):
        self.error = None
        if self.portal is None:
            try:
                bus = Gio.bus_get_sync(Gio.BusType.SESSION)
            except GLib.Error:
                self.error = "ubuntu_hotkey_error"
                self.refresh()
                return
            self.portal = PortalShortcut(bus, self.activate, self.changed)
        self.portal.start(self.desktop.strings["tray_about"])

    def toggle(self):
        if self.value.get():
            self.enable()
        else:
            self.portal.stop()

    def changed(self):
        if not self.portal.pending:
            active = bool(self.portal.trigger)
            if self.portal.failed:
                self.error = "ubuntu_hotkey_error"
            elif self.enabled != active:
                try:
                    self.desktop.preference("portal_shortcut", "1" if active else "0")
                    self.enabled = active
                except sqlite3.Error:
                    self.error = "preference_error"
        self.refresh()

    def refresh(self):
        if self.control is None or not self.control.winfo_exists():
            return
        strings = self.desktop.strings
        current = self.portal.trigger if self.portal else ""
        pending = self.portal and self.portal.pending
        self.value.set(bool(current or pending))
        self.control.configure(text=strings["hotkey_label"])
        message = strings[self.error] if self.error else (
            strings["portal_wait"] if pending else trigger_label(current) or strings["hotkey_off"])
        self.status.configure(text=message)

    def close(self):
        if self.portal:
            self.portal.close()
