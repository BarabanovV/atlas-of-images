"""GNOME custom shortcut for the running profile's About this image action."""

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gio, Gtk

from ..shortcut import KEYS, MODIFIERS, Shortcut
from .startup import profile_id


MEDIA = "org.gnome.settings-daemon.plugins.media-keys"
LIST = "custom-keybindings"
CUSTOM = MEDIA + ".custom-keybinding"


def accelerator(shortcut):
    key = shortcut.key.lower() if len(shortcut.key) == 1 else shortcut.key
    return "".join(f"<{part}>" for part in shortcut.modifier.split("+")) + key


def normalized(binding):
    return Gtk.accelerator_parse(binding)


class WallpaperHotkey:
    def __init__(self, directory, application_id):
        schemas = Gio.SettingsSchemaSource.get_default()
        if not all(schemas.lookup(name, True) for name in (MEDIA, CUSTOM)):
            raise OSError("GNOME custom keybindings unavailable")
        self.settings = Gio.Settings.new(MEDIA)
        prefix = "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/"
        self.path = f"{prefix}atlas-{profile_id(directory)}/"
        self.entry = Gio.Settings.new_with_path(CUSTOM, self.path)
        self.command = f"gapplication action {application_id} about-image"
        self.shortcut = None
        if self.path in self.settings.get_strv(LIST) and self.entry.get_string("command") == self.command:
            binding = normalized(self.entry.get_string("binding"))
            choices = (Shortcut(m, k) for m in MODIFIERS for k in KEYS)
            self.shortcut = next((s for s in choices if normalized(accelerator(s)) == binding), None)

    def change(self, shortcut):
        paths = self.settings.get_strv(LIST)
        if self.entry.get_string("command") not in ("", self.command):
            raise OSError("Shortcut belongs to another application")
        if not self.settings.is_writable(LIST) or not all(
                self.entry.is_writable(key) for key in ("name", "command", "binding")):
            raise OSError("Shortcut settings locked")
        if shortcut:
            value = accelerator(shortcut)
            if not normalized(value)[0]:
                raise OSError("Invalid shortcut")
            for path in paths:
                if path == self.path:
                    continue
                other = Gio.Settings.new_with_path(CUSTOM, path)
                if normalized(other.get_string("binding")) == normalized(value):
                    raise OSError("Shortcut already assigned")
            self.entry.delay()
            if not (self.entry.set_string("name", "Atlas of Images — About this image")
                    and self.entry.set_string("command", self.command)
                    and self.entry.set_string("binding", value)):
                self.entry.revert()
                raise OSError("Cannot save shortcut")
            self.entry.apply()
            if self.path not in paths and not self.settings.set_strv(LIST, paths + [self.path]):
                raise OSError("Cannot register shortcut")
        else:
            if self.path in paths and not self.settings.set_strv(LIST, [p for p in paths if p != self.path]):
                raise OSError("Cannot remove shortcut")
            for key in ("name", "command", "binding"):
                self.entry.reset(key)
            self.entry.apply()
        Gio.Settings.sync()
        self.shortcut = shortcut

    def close(self):
        # GNOME owns this preference across logins. The action only exists while Atlas runs.
        pass
