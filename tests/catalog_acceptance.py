"""Exercise the published metadata with disposable profiles and generated image bytes."""
from contextlib import closing, contextmanager
from io import BytesIO
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import sys
import time
import tkinter as tk
from unittest.mock import patch

from PIL import Image

from wallpaper_atlas import collection as catalog, desktop
from wallpaper_atlas.library import Library


def wait(app):
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        app.root.update()
        if not app.busy and app.photo is not None and app.current:
            return
        time.sleep(0.01)
    raise AssertionError(app.status)


@contextmanager
def window(profile, lang):
    root = tk.Tk()
    app = desktop.Desktop(root, profile, lang, None)
    try:
        wait(app)
        yield app
    finally:
        app.quit()
        app.executor.shutdown(cancel_futures=True)
        app.preview_worker.shutdown(cancel_futures=True)


def verify_card(app):
    row = app.current[0]
    record = next(r for r in app.selection.records()
                  if (r.source, r.source_id) == (row["source"], row["source_id"]))
    text = app.article.get("1.0", "end")
    assert record.title in text and record.rights in text
    if record.creator:
        assert record.creator in text
    with patch("webbrowser.open") as browser:
        app.open_source()
        browser.assert_called_once_with(record.page_url)
    return row["id"]


KEYS = ("painting/still-life", "space/space-galaxies")


def choose(profile, data, lang):
    catalog.install(data, profile / "collection.json")
    keys = KEYS
    with window(profile, lang) as app:
        for key in ("all", "painting", "space"):
            assert app.save_selection((key,))
            wait(app)
            first = verify_card(app)
            app.navigate(1)
            wait(app)
            assert verify_card(app) != first
            app.navigate(-1)
            wait(app)
            assert verify_card(app) == first
            app.next_wallpaper()
            wait(app)
            assert app.applied_id == verify_card(app)
        assert app.save_selection(keys)
        wait(app)
        label = app.collection_label()
        assert all(data["categories"][k.split("/")[1]][lang] in label for k in keys)
        assert not app.save_selection(())
        assert app.keys == keys


def restart(profile, data, lang):
    with window(profile, lang) as app:
        assert app.keys == KEYS
        assert all(data["categories"][k.split("/")[1]][lang] in app.collection_label() for k in KEYS)
        app.toggle_rotation()
        wait(app)
        applied = verify_card(app)
        assert app.applied_id == applied
        app.toggle_rotation()
        assert app.rotation_job is None
        app.navigate(1)
        wait(app)
        preview = verify_card(app)
        assert preview != applied
        with patch.object(app, "wait_dialog", side_effect=lambda dialog, parent, undo: dialog.destroy()):
            app.exclude_wallpaper()
        with closing(Library(profile)) as db:
            assert [r["id"] for r in db.excluded()] == [applied]
            assert db.applied()["id"] == applied
        assert verify_card(app) == preview
        with patch.object(app, "wait_dialog", side_effect=lambda dialog, parent, undo: undo.invoke()):
            app.exclude_current()
        with closing(Library(profile)) as db:
            assert [r["id"] for r in db.excluded()] == [applied]


def restore(profile, data, lang):
    with closing(Library(profile)) as db:
        applied, = [r["id"] for r in db.excluded()]
    with window(profile, lang) as app:
        assert verify_card(app) != applied
        app.restore_image(applied)
        with closing(Library(profile)) as db:
            assert not db.excluded()
    print(lang, "sections, metadata, links, Back/Next, tray action, restart, rotation, exclusion, undo and restore passed", flush=True)


if __name__ == "__main__":
    buffer = BytesIO()
    Image.new("RGB", (1024, 768), "#456789").save(buffer, "JPEG")
    hosted = os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted"
    if not hosted and os.environ.get("ATLAS_ISOLATED_TEST") != "1":
        raise SystemExit("Use only in an isolated desktop")
    if len(sys.argv) == 1:
        with TemporaryDirectory() as tmp:
            for language in ("en", "ru", "es", "ca"):
                for phase in ("choose", "restart", "restore"):
                    subprocess.run([sys.executable, "-u", __file__, tmp, language, phase], check=True)
    else:
        folder, language, phase = sys.argv[1:]
        source = Path("published/catalog/v1/collection.json") if hosted else Path(os.environ["ATLAS_TEST_CATALOG"])
        with patch("wallpaper_atlas.library.open_url", lambda *a, **kw: BytesIO(buffer.getvalue())):
            steps = {"choose": choose, "restart": restart, "restore": restore}
            steps[phase](Path(folder) / language, catalog.read(source), language)
