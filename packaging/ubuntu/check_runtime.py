"""Run under check.sh inside the extracted Snap, with an isolated X server."""

import ssl
import tkinter as tk

from PIL import Image

from wallpaper_atlas import collection, desktop
from wallpaper_atlas.library import Library, data_directory
from wallpaper_atlas.platforms.ubuntu.portal import ShortcutSettings
from wallpaper_atlas.platforms.ubuntu.session import register
from wallpaper_atlas.platforms.ubuntu.startup import entry_path, set_startup
from wallpaper_atlas.platforms.ubuntu.tray import Gtk, Indicator
from wallpaper_atlas.platforms.ubuntu.wallpaper import SCHEMA, gsettings

profile = data_directory()
assert profile.is_relative_to("/tmp/common")
assert collection.BUNDLED.is_relative_to("/snap/atlas-of-images")
assert ssl.create_default_context().get_ca_certs()
assert "scaled" in gsettings("range", SCHEMA, "picture-options")
assert Gtk.MAJOR_VERSION == 3 and Indicator.Indicator
data = collection.load(profile)
assert data["records"]
print("Catalog:", data["data_version"], len(data["records"]))
assert desktop.new_install(profile, False)
desktop.enable_first_login(profile, ubuntu_session=True)
assert "Exec=atlas-of-images --startup" in entry_path(profile).read_text()
set_startup(profile, False)
instance = register(profile, True)
assert register(profile, False) is None and instance.take_activation()

library = Library(profile)
assert not desktop.new_install(profile, False)
assert not entry_path(profile).exists()
try:
    library.import_records(collection.Selection(data, "all", "en").records())
    library.mark_applied(2)
    Image.new("RGB", (120, 80), "green").save(library.cache / "1.jpg")
finally:
    library.close()

root = tk.Tk()
desktop.set_window_icon(root)
window = desktop.Desktop(root, profile, "en", 1)
window.warm_next = lambda: None
window.ubuntu_session = instance
window.portal_shortcut = ShortcutSettings(window, window.toggle_wallpaper_info)
observed = []


def verify_settings():
    controls = window.portal_shortcut
    try:
        for lang in ("en", "ru", "es", "ca"):
            window.language = lang
            window.translate()
            observed.append(controls.control.cget("text") == window.strings["hotkey_label"]
                            and controls.status.cget("text") == window.strings["hotkey_off"])
    finally:
        window.settings.destroy()


def open_settings():
    root.after(250, verify_settings)
    window.open_settings()


root.after(700, open_settings)


def finish():
    observed.append(bool(window.current and window.photo and window.status == "ready"))
    try:
        root.withdraw()
        window.portal_shortcut.activate()
        observed.append(window.info_item == 2 and window.current[0]["id"] == 1
                        and root.state() == "withdrawn")
        first = window.wallpaper_info
        first.update_idletasks()
        width = first.winfo_width()
        window.portal_shortcut.activate()
        observed.append(not first.winfo_exists() and root.state() == "withdrawn")
        def write_tall_article(article, record):
            article.configure(state="normal")
            article.insert("end", "Title\n", "title")
            article.insert("end", "\n".join(["Description"] * 24))
            article.configure(state="disabled")
            window.test_article = article

        window.write_article = write_tall_article
        window.window_monitor = lambda: (0, 0, root.winfo_screenwidth(), 1800)
        window.portal_shortcut.activate()
        window.wallpaper_info.update_idletasks()
        observed.append(window.wallpaper_info.winfo_width() == width
                        and window.test_article.yview() == (0.0, 1.0))
        observed.append(window.wallpaper_info.winfo_exists() and window.info_item == 2
                        and root.state() == "withdrawn")
    finally:
        window.quit()

root.after(2500, finish)
root.mainloop()
window.executor.shutdown(wait=True)
instance.lock.close()
window.preview_worker.shutdown(wait=True)
assert observed == [True] * 9 and window.photo is None
print("Tk preview, GTK, TLS roots, GSettings schema, profile lock, login entry, localized shortcuts and hidden wallpaper card passed.")
