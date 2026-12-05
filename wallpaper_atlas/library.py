import os
from pathlib import Path
import sqlite3
import tempfile

from PIL import Image, ImageOps

from .sources import ImageRecord, open_url


def data_directory() -> Path:
    if os.name == "nt":
        return Path(os.environ["LOCALAPPDATA"]) / "WallpaperAtlas"
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "wallpaper-atlas"


class Library:
    def __init__(self, directory: Path):
        self.directory = directory
        directory.mkdir(parents=True, exist_ok=True)
        self.cache = directory / "images"
        self.cache.mkdir(exist_ok=True)
        self.db = sqlite3.connect(directory / "atlas.sqlite3")
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
            PRAGMA foreign_keys = ON;
            CREATE TABLE IF NOT EXISTS images (
                id INTEGER PRIMARY KEY,
                source TEXT NOT NULL, source_id TEXT NOT NULL, title TEXT NOT NULL,
                creator TEXT, date TEXT, description TEXT, page_url TEXT NOT NULL,
                image_url TEXT NOT NULL, rights TEXT,
                blocked INTEGER NOT NULL DEFAULT 0,
                UNIQUE(source, source_id)
            );
            CREATE TABLE IF NOT EXISTS history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                image_id INTEGER NOT NULL REFERENCES images(id),
                selected_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS desktop (
                slot INTEGER PRIMARY KEY CHECK (slot=1),
                image_id INTEGER NOT NULL REFERENCES images(id)
            );
        """)

    def close(self):
        self.db.close()

    def import_records(self, records: list[ImageRecord]):
        with self.db:
            self.db.executemany("""
                INSERT INTO images (source, source_id, title, creator, date, description,
                                    page_url, image_url, rights)
                VALUES (:source, :source_id, :title, :creator, :date, :description,
                        :page_url, :image_url, :rights)
                ON CONFLICT(source, source_id) DO UPDATE SET
                    title=excluded.title, creator=excluded.creator, date=excluded.date,
                    description=excluded.description, page_url=excluded.page_url,
                    image_url=excluded.image_url, rights=excluded.rights
            """, [vars(record) for record in records])

    def list_images(self):
        return self.db.execute("SELECT * FROM images WHERE blocked=0 ORDER BY id").fetchall()

    def current(self):
        return self.db.execute("""
            SELECT images.* FROM history JOIN images ON images.id=history.image_id
            ORDER BY history.id DESC LIMIT 1
        """).fetchone()

    def block(self, image_id: int) -> bool:
        with self.db:
            return bool(self.db.execute("UPDATE images SET blocked=1 WHERE id=?", (image_id,)).rowcount)

    def candidates(self, source: str | None):
        return self.db.execute("""
            SELECT images.* FROM images
            WHERE blocked=0 AND (? IS NULL OR source=?)
            ORDER BY coalesce((SELECT max(id) FROM history WHERE image_id=images.id), 0),
                     random() LIMIT 8
        """, (source, source)).fetchall()

    def image(self, image_id: int):
        return self.db.execute("SELECT * FROM images WHERE id=?", (image_id,)).fetchone()

    def prepare_next(self, source: str | None):
        candidates = self.candidates(source)
        if not candidates:
            raise ValueError("No matching images. Run refresh first.")
        for row in candidates:
            try:
                path = self.prepare(row)
            except (OSError, ValueError, Image.DecompressionBombError) as error:
                last_error = error
                continue
            return row, path
        raise ValueError(f"No downloadable images in this batch: {last_error}")

    def select(self, image_id: int):
        with self.db:
            self.db.execute("INSERT INTO history (image_id) VALUES (?)", (image_id,))
            self.db.execute("DELETE FROM history WHERE id NOT IN (SELECT id FROM history ORDER BY id DESC LIMIT 100)")

    def mark_applied(self, image_id: int):
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO desktop (slot, image_id) VALUES (1, ?)", (image_id,))

    def prepare(self, row: sqlite3.Row) -> Path:
        destination = self.cache / f"{row['id']}.jpg"
        if destination.exists():
            destination.touch()
            return destination
        with tempfile.TemporaryDirectory(dir=self.cache) as staging:
            original = Path(staging) / "download"
            rendered = Path(staging) / "wallpaper.jpg"
            limit = 48 * 1024 * 1024
            with open_url(row["image_url"], "image/*") as response, original.open("wb") as file:
                total = 0
                while chunk := response.read(64 * 1024):
                    total += len(chunk)
                    if total > limit:
                        raise ValueError("Source image exceeds the download size limit")
                    file.write(chunk)
            with Image.open(original) as image:
                if image.width * image.height > 64_000_000:
                    raise ValueError("Source image exceeds the pixel limit")
                corrected = ImageOps.exif_transpose(image)
                corrected.thumbnail((3840, 3840), Image.Resampling.LANCZOS)
                corrected.convert("RGB").save(rendered, quality=92)
            rendered.replace(destination)
        return destination

    def trim_cache(self, limit_bytes: int = 250 * 1024 * 1024, limit_files: int = 8,
                   *, protected: Path | None = None):
        current = self.current()
        keep = self.cache / f"{current['id']}.jpg" if current else None
        files = sorted(self.cache.glob("*.jpg"), key=lambda path: path.stat().st_mtime, reverse=True)
        applied = self.db.execute("SELECT image_id FROM desktop WHERE slot=1").fetchone()
        applied_path = self.cache / f"{applied['image_id']}.jpg" if applied else None
        protected_paths = {keep, protected, applied_path}
        files.sort(key=lambda path: path not in protected_paths)
        total_bytes = 0
        total_files = 0
        for path in files:
            size = path.stat().st_size
            if path in protected_paths or (total_files < limit_files and total_bytes + size <= limit_bytes):
                total_bytes += size
                total_files += 1
            else:
                path.unlink()
