"""Run under check.sh inside the extracted Snap, with an isolated X server."""

import ssl
import tkinter as tk

from PIL import Image

from wallpaper_atlas import collection, desktop
from wallpaper_atlas.library import Library, data_directory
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
set_startup(profile, True)
assert "Exec=atlas-of-images --startup" in entry_path(profile).read_text()
set_startup(profile, False)
instance = register(profile, True)
assert register(profile, False) is None and instance.take_activation()

library = Library(profile)
try:
    library.import_records(collection.Selection(data, "all", "en").records())
    Image.new("RGB", (120, 80), "green").save(library.cache / "1.jpg")
finally:
    library.close()

root = tk.Tk()
desktop.set_window_icon(root)
window = desktop.Desktop(root, profile, "en", 1)
window.warm_next = lambda: None
observed = []

def finish():
    observed.append(bool(window.current and window.photo and window.status == "ready"))
    window.quit()

root.after(2500, finish)
root.mainloop()
window.executor.shutdown(wait=True)
instance.lock.close()
window.preview_worker.shutdown(wait=True)
assert observed == [True] and window.photo is None
print("Tk preview, GTK, TLS roots, GSettings schema, profile lock and login entry passed.")
