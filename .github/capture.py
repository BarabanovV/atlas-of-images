"""Store listing capture on an isolated Windows runner using the released UI."""
import ctypes
import hashlib
import json
import logging
import os
from pathlib import Path
import time
from urllib.request import urlopen

from PIL import Image
from wallpaper_atlas import collection, gallery
from wallpaper_atlas.library import Library
from wallpaper_atlas.platforms.windows.gallery import WindowsGallery, enable_dpi

PAGES = "https://raw.githubusercontent.com/BarabanovV/atlas-of-images/e6009f02cb1052fc7509d0f77f4e72a2b5482748/catalog/v1/"
SHA = "6512e64576911f83ae61cce1e2997c2bd3b038b5225b4597f73f4d1304662423"
STARRY, RIO = 929, 1400
ORDER = [STARRY, RIO, 930, 928, 1411, 946, 1403, 967, 957, 995,
         933, 954, 981, 956, 1008, 958, 968, 931, 1348]
folder = Path("demo").resolve()
folder.mkdir()
content = urlopen(PAGES + "collection.json", timeout=40).read()
assert hashlib.sha256(content).hexdigest() == SHA
(folder / "collection.json").write_bytes(content)
rows = collection.decode(content)["records"]
lib = Library(folder)
indices = list(range(len(rows)))
positions = sorted(range(1, len(rows) + 1), key=lambda n: hashlib.sha256(str(n).encode()).digest())
for index, pos in zip(ORDER, positions):
    old = indices.index(index)
    indices[old], indices[pos - 1] = indices[pos - 1], indices[old]
lib.import_records([collection.as_image(rows[k], "en") for k in indices])
ids = {k: indices.index(k) + 1 for k in ORDER}
pending = list(ORDER)
for attempt in range(3):
    for k in pending.copy():
        item = ids[k]
        image = rows[k]["image"]
        assert image["rights"]["status"] in {"CC0-1.0", "public-domain"}
        try:
            if k in (STARRY, RIO) and not (lib.cache / f"{item}.jpg").exists():
                with gallery.open_url(image["url"], "image/*", timeout=40) as stream:
                    original = stream.read(48 * 1024 * 1024 + 1)
                assert hashlib.sha256(original).hexdigest() == image["sha256"]
                (lib.cache / f"{item}.jpg").write_bytes(original)
            gallery.thumbnail(folder, item, rows[k])
            print("Prepared", k)
            pending.remove(k)
        except (OSError, ValueError) as error:
            print("Retry", k, str(error)[:150])
        time.sleep(0.65)
    if not pending:
        break
    time.sleep(15)
assert not pending, pending
for k in (930, STARRY):
    lib.select(ids[k])
lib.mark_applied(ids[STARRY])
for k in (929, 946, 957, 1403, 1411, 967, 958, 995):
    lib.set_favorite(ids[k], True)
for k, v in dict(language="en", rotation_enabled="1", rotation_interval="5",
                 collection_keys='["all"]', favorite_weight="3", background_style="glow").items():
    lib.set_preference(k, v)
lib.close()

logging.basicConfig(level=logging.INFO)
enable_dpi()
assert ctypes.windll.ole32.OleInitialize(None) >= 0
import clr
bindings = Path("bindings").resolve()
dlls = os.add_dll_directory(str(bindings))
ctypes.WinDLL(str(bindings / "WebView2Loader.dll"))
clr.AddReference("System.Drawing")
clr.AddReference("System.Windows.Forms")
for assembly in ("Core", "WinForms"):
    clr.AddReference(str(bindings / f"Microsoft.Web.WebView2.{assembly}.dll"))
from System.Windows.Forms import Application, DockStyle
from System.Drawing import Size
from System.IO import File
from Microsoft.Web.WebView2.Core import CoreWebView2CapturePreviewImageFormat

class Capture(WindowsGallery):
    def refresh_catalog(self):
        pass

    def change(self, *args, **kwargs):
        raise AssertionError("This capture must never set system wallpaper")

    def image_request(self, kind, item, respond):
        if item in ids.values():
            super().image_request(kind, item, respond)
        else:
            respond(b"")

def wait(seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        Application.DoEvents()
        time.sleep(.01)

def until(test):
    deadline = time.monotonic() + 35
    while not test():
        assert time.monotonic() < deadline, "WebView2 timeout"
        wait(.05)

def js(code):
    task = client.view.CoreWebView2.ExecuteScriptAsync(code)
    until(lambda: task.IsCompleted)
    return json.loads(task.Result)

def capture(name, action, page):
    js(f"""document.querySelector('{action}').click()""")
    js("document.activeElement?.blur()")
    wait(1)
    for _ in range(25):
        stats = js("""({page:state.page, viewport:[innerWidth,innerHeight],
          language:profile.language, title:document.getElementById('work-title')?.textContent,
          count:document.getElementById('count')?.textContent,
          missing:Array.from(document.images).filter(im=>{
            let b=im.getBoundingClientRect();
            return b.top<innerHeight-70 && b.bottom>0 && b.width>0 && !im.naturalWidth
          }).map(im=>im.src), overflow:document.documentElement.scrollWidth>innerWidth})""")
        if not stats["missing"]:
            break
        wait(.3)
    print(language, name, stats)
    assert stats["language"] == language and stats["page"] == page
    assert not stats["missing"] and not stats["overflow"]
    wait(.4)
    output = dest / (name + ".png")
    stream = File.Create(str(output))
    try:
        job = client.view.CoreWebView2.CapturePreviewAsync(CoreWebView2CapturePreviewImageFormat.Png, stream)
        until(lambda: job.IsCompleted)
        job.GetAwaiter().GetResult()
    finally:
        stream.Dispose()
    with Image.open(output) as frame:
        assert frame.width >= 1366 and frame.height >= 768 and frame.format == "PNG"
        assert frame.convert("L").getextrema()[1] - frame.convert("L").getextrema()[0] > 100

Application.EnableVisualStyles()
client = Capture(folder)
try:
    client.window.ClientSize = Size(1600, 900)
    client.show_window()
    until(lambda: client.ready)
    client.view.Dock = getattr(DockStyle, "None")
    client.view.Size = Size(1600, 900)
    for language in ("en", "ru", "es", "ca"):
        dest = Path("screenshots", language).resolve()
        dest.mkdir(parents=True)
        client.model.language = language
        client.reload()
        until(lambda: client.ready)
        wait(.6)
        capture("01-desktop", '[data-action="desk"]', "desk")
        capture("02-catalog", '[data-action="catalog"]', "catalog")
        capture("03-photo", f'[data-action="detail"][data-id="{ids[RIO]}"]', "detail")
        capture("04-settings", '[data-action="settings"]', "settings")
finally:
    client.quit()
    ctypes.windll.ole32.OleUninitialize()
