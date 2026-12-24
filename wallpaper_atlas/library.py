from concurrent.futures import CancelledError
from hashlib import sha256
import os
from pathlib import Path
import sqlite3
import tempfile
from time import monotonic

from PIL import Image, ImageOps

from .shuffle import Turn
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
            CREATE TABLE IF NOT EXISTS favorites (
                image_id INTEGER PRIMARY KEY REFERENCES images(id) ON DELETE CASCADE
            );
            CREATE TABLE IF NOT EXISTS original_hashes (
                image_id INTEGER PRIMARY KEY REFERENCES images(id) ON DELETE CASCADE,
                digest TEXT NOT NULL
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
            CREATE TABLE IF NOT EXISTS preferences (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS topic_images (
                topic TEXT NOT NULL,
                image_id INTEGER NOT NULL REFERENCES images(id),
                PRIMARY KEY(topic, image_id)
            );
        """)

        # Seed old profiles once. An empty table on a later open must stay empty
        # even if a preview has since been added to the navigation history.
        if not self.db.execute("SELECT 1 FROM sqlite_master WHERE name='rotation_progress'").fetchone():
            self.db.executescript("""
                BEGIN IMMEDIATE;
                CREATE TABLE IF NOT EXISTS rotation_progress (
                    image_id INTEGER PRIMARY KEY REFERENCES images(id) ON DELETE CASCADE,
                    plays INTEGER NOT NULL
                );
                INSERT OR IGNORE INTO rotation_progress SELECT DISTINCT image_id, 1 FROM history;
                COMMIT;
            """)

    def close(self):
        self.db.close()

    def preference(self, key: str) -> str | None:
        row = self.db.execute("SELECT value FROM preferences WHERE key=?", (key,)).fetchone()
        return row["value"] if row else None

    def set_preference(self, key: str, value: str):
        with self.db:
            self.db.execute("""
                INSERT INTO preferences VALUES (?, ?)
                ON CONFLICT(key) DO UPDATE SET value=excluded.value
            """, (key, value))

    def import_records(self, records: list[ImageRecord], *, topic: str | None = None):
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
            for record in records:
                if record.source != "commons":
                    continue
                if not record.sha256:
                    raise ValueError("Missing photograph checksum")
                item = self.db.execute("""
                    SELECT images.id, digest FROM images
                    LEFT JOIN original_hashes ON image_id=images.id
                    WHERE source='commons' AND source_id=?
                """, (record.source_id,)).fetchone()
                if item["digest"] != record.sha256:
                    (self.cache / f"{item['id']}.jpg").unlink(missing_ok=True)
                    self.db.execute("INSERT OR REPLACE INTO original_hashes VALUES (?,?)",
                                    (item["id"], record.sha256))
            if topic is not None:
                self.db.executemany("""
                    INSERT OR IGNORE INTO topic_images (topic, image_id)
                    SELECT ?, id FROM images WHERE source=? AND source_id=?
                """, [(topic, record.source, record.source_id) for record in records])

    def list_images(self):
        return self.db.execute("SELECT * FROM images WHERE blocked=0 ORDER BY id").fetchall()

    def current(self):
        return self.db.execute("""
            SELECT images.* FROM history JOIN images ON images.id=history.image_id
            ORDER BY history.id DESC LIMIT 1
        """).fetchone()

    def favorites(self):
        return self.db.execute("""
            SELECT images.* FROM images JOIN favorites ON image_id=images.id
            WHERE blocked=0 ORDER BY title, images.id
        """).fetchall()

    def set_favorite(self, image_id, enabled):
        with self.db:
            if enabled:
                self.db.execute("""
                    INSERT OR IGNORE INTO favorites SELECT id FROM images WHERE id=? AND blocked=0
                """, (image_id,))
            else:
                self.db.execute("DELETE FROM favorites WHERE image_id=?", (image_id,))

    def favorite_weight(self):
        value = self.preference("favorite_weight")
        return int(value) if value in ("1", "2", "3", "5") else 2

    def excluded(self):
        return self.db.execute("SELECT * FROM images WHERE blocked=1 ORDER BY title, id").fetchall()

    def restore(self, image_id: int) -> bool:
        with self.db:
            return bool(self.db.execute(
                "UPDATE images SET blocked=0 WHERE id=? AND blocked=1", (image_id,)).rowcount)

    def block(self, image_id: int) -> bool:
        with self.db:
            return bool(self.db.execute("UPDATE images SET blocked=1 WHERE id=? AND blocked=0", (image_id,)).rowcount)

    def candidates(self, source: str | None):
        return self.db.execute("""
            SELECT images.* FROM images
            WHERE blocked=0 AND (? IS NULL OR source=?)
            ORDER BY coalesce((SELECT max(id) FROM history WHERE image_id=images.id), 0),
                     random() LIMIT 8
        """, (source, source)).fetchall()

    def topic_candidates(self, routes: list[tuple[str, str]], exclude: int | None, *, unseen: bool,
                         cached_only: bool = False):
        pairs = ", ".join("(?, ?)" for _ in routes)
        route_values = [value for route in routes for value in route]
        cached_filter = ""
        if cached_only:
            cached_ids = [int(path.stem) for path in self.cache.glob("*.jpg") if path.stem.isascii()
                          and path.stem.isdecimal()]
            if not cached_ids:
                return []
            cached_filter = "AND images.id IN (" + ", ".join("?" for _ in cached_ids) + ")"
            route_values.extend(cached_ids)
        return self.db.execute("""
            SELECT images.* FROM images
            LEFT JOIN (
                SELECT image_id, max(id) AS last_seen FROM history GROUP BY image_id
            ) AS visits ON visits.image_id=images.id
            WHERE images.blocked=0
                AND EXISTS (
                    SELECT 1 FROM topic_images AS membership
                    WHERE membership.image_id=images.id
                      AND (images.source, membership.topic) IN (VALUES """ + pairs + """)
                )
                """ + cached_filter + """
                AND (? IS NULL OR images.id != ?)
                AND (?=0 OR visits.last_seen IS NULL)
            ORDER BY coalesce(visits.last_seen, 0), random() LIMIT 8
        """, (*route_values, exclude, exclude, unseen)).fetchall()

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

    def _append_history(self, image_id):
        self.db.execute("INSERT INTO history (image_id) VALUES (?)", (image_id,))
        self.db.execute("DELETE FROM history WHERE id NOT IN (SELECT id FROM history ORDER BY id DESC LIMIT 100)")

    def select(self, image_id: int):
        with self.db:
            self._append_history(image_id)

    def mark_applied(self, image_id: int, *, turn: Turn | None = None, remember=False):
        """Commit a successful desktop change. Direct choices never spend extra favorite turns."""
        with self.db:
            if remember:
                self._append_history(image_id)
            self.db.execute("INSERT OR REPLACE INTO desktop (slot, image_id) VALUES (1, ?)", (image_id,))
            if turn and turn.reset:
                self.db.executemany("DELETE FROM rotation_progress WHERE image_id=?", ((i,) for i in turn.reset))
            self.db.execute("""
                INSERT INTO rotation_progress VALUES (?, 1)
                ON CONFLICT(image_id) DO UPDATE SET plays=plays+1 WHERE ?
            """, (image_id, turn is not None))

    def applied(self):
        return self.db.execute("""
            SELECT images.* FROM desktop JOIN images ON images.id = desktop.image_id WHERE desktop.slot = 1
        """).fetchone()

    def prepare(self, row: sqlite3.Row, *, timeout: float = 15, stop=None) -> Path:
        destination = self.cache / f"{row['id']}.jpg"
        if destination.exists():
            destination.touch()
            return destination
        with tempfile.TemporaryDirectory(dir=self.cache) as staging:
            original = Path(staging) / "download"
            rendered = Path(staging) / "wallpaper.jpg"
            limit = 48 * 1024 * 1024
            deadline = monotonic() + timeout
            digest = sha256() if "source" in row.keys() and row["source"] == "commons" else None
            with open_url(row["image_url"], "image/*", timeout=timeout) as response, original.open("wb") as file:
                total = 0
                while chunk := response.read1(64 * 1024):
                    if stop is not None and stop.is_set():
                        raise CancelledError()
                    if monotonic() >= deadline:
                        raise TimeoutError("Image download took too long")
                    total += len(chunk)
                    if total > limit:
                        raise ValueError("Source image exceeds the download size limit")
                    file.write(chunk)
                    if digest:
                        digest.update(chunk)
            if digest:
                expected = self.db.execute("SELECT digest FROM original_hashes WHERE image_id=?",
                                           (row["id"],)).fetchone()
                if not expected or expected[0] != digest.hexdigest():
                    raise ValueError("Photograph changed since review")
            with Image.open(original) as image:
                if image.width * image.height > 64_000_000:
                    raise ValueError("Source image exceeds the pixel limit")
                ImageOps.exif_transpose(image, in_place=True)
                image.thumbnail((3840, 3840), Image.Resampling.LANCZOS)
                rgb = image if image.mode == "RGB" else image.convert("RGB")
                rgb.save(rendered, quality=92)
            rendered.replace(destination)
        return destination

    def trim_cache(self, limit_bytes: int = 250 * 1024 * 1024, limit_files: int = 8,
                   *, protected: Path | None = None, preview: Path | None = None):
        current = self.current()
        keep = self.cache / f"{current['id']}.jpg" if current else None
        files = sorted(self.cache.glob("*.jpg"), key=lambda path: path.stat().st_mtime, reverse=True)
        applied = self.db.execute("SELECT image_id FROM desktop WHERE slot=1").fetchone()
        applied_path = self.cache / f"{applied['image_id']}.jpg" if applied else None
        protected_paths = {keep, protected, applied_path, preview}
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
