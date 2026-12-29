"""Exercise the real gallery bridge with synthetic images in a disposable profile."""

from collections import Counter
from contextlib import ExitStack
from io import BytesIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import monotonic, sleep
from unittest.mock import patch

from PIL import Image

from test_collection import sample
from wallpaper_atlas import gallery_controller
from wallpaper_atlas.gallery import thumbnail_url


SCROLL = """
(() => {
  const tiles = document.querySelectorAll('#grid .media');
  const first = tiles[0], last = tiles[tiles.length - 1];
  const height = main.scrollHeight;
  const grid = document.getElementById('grid');
  const columns = grid.firstElementChild.childElementCount;
  const paired = grid.classList.contains('pair') && columns === (grid.clientWidth >= 700 ? 2 : 1);
  const check = setInterval(() => {
    if (!first.querySelector('img')?.naturalWidth) return;
    main.scrollTop = main.scrollHeight;
    if (!last.querySelector('img')?.naturalWidth) return;
    clearInterval(check);
    send('result', { paired, columns, stable: height === main.scrollHeight, bottom: main.scrollTop > 0 });
  }, 100);
})();
"""


WHEEL = """
(() => {
  const bottom = main.scrollTop;
  const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;
  main.addEventListener('wheel', (event) => {
    const positions = new Set();
    const start = performance.now();
    function sample() {
      if (main.scrollTop !== bottom) positions.add(main.scrollTop);
      if (performance.now() - start < 400) return requestAnimationFrame(sample);
      send('motion', { reduced, handled: event.defaultPrevented, frames: positions.size,
                       moved: bottom - main.scrollTop, distance: -event.deltaY, units: event.wheelDeltaY,
                       cancelable: event.cancelable, mode: event.deltaMode, scale: devicePixelRatio });
    }
    requestAnimationFrame(sample);
  }, { once: true });
  send('notch', { x: innerWidth / 2, y: innerHeight / 2 });
})();
"""


# Keep the native image bridge offline. Exercise the same selection logic as the arrow buttons.
PREVIEWS = """
(() => {
  const ids = works.slice(0, 12).map(w => w.id);
  state.eligible = new Set(ids);
  state.excluded.add(ids.pop());
  state.preview = state.current = ids.shift();
  state.previous = [ids[0]];
  const deadline = state.deadline;
  const previews = ids.map(() => {
    stepPreview(false);
    return state.preview;
  });
  stepPreview(true);
  const back = state.preview;
  stepPreview(false);
  send('previews', {
    covered: new Set(previews).size === ids.length && previews.every(id => ids.includes(id)),
    recentLast: previews.at(-1) === ids[0],
    retraced: back === previews.at(-2) && state.preview === previews.at(-1),
    unchanged: state.current === works[0].id && state.deadline === deadline && state.previous.length === 1,
  });
})();
"""


def scroll_up(view, data):
    # Target only this test WebView, without moving the system pointer.
    if sys.platform == "win32":
        event = dict(type="mouseWheel", x=data["x"], y=data["y"], deltaX=0, deltaY=-100)
        view.CoreWebView2.CallDevToolsProtocolMethodAsync("Input.dispatchMouseEvent", json.dumps(event))
        return

    from gi.repository import Gdk
    event = Gdk.Event.new(Gdk.EventType.SCROLL)
    event.window = view.get_window()
    event.set_device(view.get_display().get_default_seat().get_pointer())
    event.x = view.get_allocated_width() // 2
    event.y = view.get_allocated_height() // 2
    event.direction = Gdk.ScrollDirection.UP
    view.event(event)


def exercise(host, run):
    catalog = sample()
    row = catalog["records"][0]
    catalog["records"] = [
        dict(row, record_id=str(i), image=dict(
            row["image"], url=f"https://openaccess-cdn.clevelandart.org/{i}_print.jpg"))
        for i in range(500)
    ]
    jpeg = BytesIO()
    Image.new("RGB", (240, 160), "teal").save(jpeg, "JPEG")
    attempts = Counter()
    result = {}
    started = monotonic()

    class Probe(host):
        peak = 0

        def initialize(self):
            # Leave rotation, catalog refresh and the user's desktop alone.
            works = list(self.model.works())
            self.edges = [thumbnail_url(self.model.rows[int(w["id"])]) for w in (works[0], works[-1])]

        def startup_enabled(self):
            return False

        def image_request(self, *args):
            super().image_request(*args)
            self.peak = max(self.peak, len(self.pending))

        def handle(self, data):
            if data["action"] == "ready":
                self.ready = True
                self.cancel(startup_timeout)
                print(f"Gallery ready after {monotonic() - started:.1f}s", flush=True)
                self.later(15000, self.quit)
                self.evaluate(SCROLL)
            elif data["action"] == "result":
                result.update(data)
                self.evaluate(WHEEL)
            elif data["action"] == "notch":
                scroll_up(self.view, data)
            elif data["action"] == "motion":
                print("Wheel sample:", data, flush=True)
                if data["reduced"] and sys.platform == "win32" and "tested_reduced" not in result:
                    # Some hosted desktops turn animations off. Check the opt-out first,
                    # then opt into motion only in this disposable WebView.
                    result["tested_reduced"] = not data["handled"]
                    media = {"features": [{"name": "prefers-reduced-motion", "value": "no-preference"}]}
                    self.view.CoreWebView2.CallDevToolsProtocolMethodAsync(
                        "Emulation.setEmulatedMedia", json.dumps(media))
                    self.later(300, lambda: self.evaluate(WHEEL))
                else:
                    result.update(data)
                    self.evaluate(PREVIEWS)
            elif data["action"] == "previews":
                result["previews"] = data
                self.later(1, self.quit)

    def download(url):
        attempts[url] += 1
        sleep(0.06)
        if url in client.edges and attempts[url] == 1:
            raise TimeoutError("Simulated first attempt")
        return jpeg.getvalue()

    with TemporaryDirectory(ignore_cleanup_errors=True) as folder, \
            patch("wallpaper_atlas.gallery.collection.load", return_value=catalog), \
            patch("wallpaper_atlas.gallery.download_thumbnail", download):
        client = Probe(Path(folder))
        # A cold WebView2 runtime can take longer than the entire scroll test to start.
        startup_timeout = client.later(90000, client.quit)
        client.show_window()
        run()
        assert result.get("bottom") and result["stable"] and result["paired"], (
            result, client.ready, client.peak, [attempts[url] for url in client.edges])
        assert result.get("tested_reduced", True), result
        assert result.get("handled") and result["frames"] > 1, result
        assert result["distance"] > 0 and abs(result["moved"] - result["distance"]) < 1, result
        print(f"Wheel moved {result['moved']} px in {result['frames']} frames")
        previews = result.get("previews", {})
        assert all(previews.get(k) for k in ("covered", "recentLast", "retraced", "unchanged")), previews
        print("Desktop previews covered only the selection, deferred recent work and retraced history")
        assert [attempts[url] for url in client.edges] == [2, 2], attempts
        assert 0 < client.peak <= 3 and len(attempts) < 100, (client.peak, len(attempts))
        print(f"Recovered first and last thumbnail, {result['columns']} per row, "
              f"stable scroll height, peak {client.peak} pending")


def windows(runtime):
    import ctypes
    import os
    from wallpaper_atlas.platforms.windows import gallery

    if ctypes.windll.ole32.OleInitialize(None) < 0:
        raise OSError("A Windows STA is required")
    try:
        import clr
        with ExitStack() as stack:
            stack.enter_context(os.add_dll_directory(str(runtime)))
            for assembly in ("System.Drawing", "System.Windows.Forms"):
                clr.AddReference(assembly)
            for name in ("Core", "WinForms"):
                clr.AddReference(str(runtime / f"Microsoft.Web.WebView2.{name}.dll"))
            from System.Windows.Forms import Application
            for name in ("WindowsTray", "WallpaperHotkey", "WorkspaceWatcher"):
                stack.enter_context(patch.object(gallery, name))
            gallery_controller.UI = runtime / "wallpaper_atlas/assets/gallery"
            exercise(gallery.WindowsGallery, Application.Run)
    finally:
        ctypes.windll.ole32.OleUninitialize()


if __name__ == "__main__":
    if sys.platform == "win32":
        windows(Path(sys.argv[1]).resolve())
    else:
        from wallpaper_atlas.platforms.ubuntu.gallery import Client, Gtk
        exercise(Client, Gtk.main)
