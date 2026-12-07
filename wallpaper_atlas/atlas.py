from concurrent.futures import CancelledError
import random
import re
from time import monotonic, time
from urllib.error import HTTPError

from PIL import Image

from .catalog import SOURCE_TOPICS
from .collection import Selection
from .library import Library
from .mnac import PAINTINGS, mnac_page
from .sources import museum_page, space_page


MUSEUM_QUERIES = {
    "all_painting": "", "landscape": "landscape", "seascape": "seascape",
    "still_life": "still life", "portrait": "portrait", "impressionism": "impressionism",
}
BATCH_SIZE = 12
MNAC_REFRESH_SECONDS = 7 * 24 * 60 * 60


def catalog_feed(source: str, topic: str):
    if source == "apod":
        return source, "space"
    if source == "mnac":
        return source, "all_painting"
    return source, topic


def refresh_mnac(library: Library, *, timeout: float):
    key = "atlas_mnac_refreshed"
    if time() - float(library.preference(key) or 0) < MNAC_REFRESH_SECONDS:
        return
    records = mnac_page(timeout=timeout)
    library.import_records(records)
    with library.db:
        library.db.execute("DELETE FROM topic_images WHERE image_id IN (SELECT id FROM images WHERE source = 'mnac')")
        memberships = [(topic, row.source_id) for row in records
                       for topic in ("all_painting", PAINTINGS[int(row.source_id)]) if topic]
        library.db.executemany("""
            INSERT INTO topic_images (topic, image_id)
            SELECT ?, id FROM images WHERE source = 'mnac' AND source_id = ?
        """, memberships)
    library.set_preference(key, str(time()))


def space_topics(title: str) -> tuple[str, ...]:
    topics = ["space"]
    if re.search(r"\b(galax(?:y|ies)|nebul(?:a|ae|as)|milky way|andromeda)\b", title, re.I):
        topics.append("deep_space")
    if re.search(r"\bmilky way\b", title, re.I):
        topics.append("milky_way")
    if re.search(r"\b(sun|moon|mercury|venus|earth|mars|jupiter|saturn|uranus|neptune|pluto|"
                 r"comet\w*|asteroid\w*|solar|supermoon)\b", title, re.I):
        topics.append("solar_system")
    return tuple(topics)


def refresh_topic(library: Library, source: str, topic: str, *, timeout: float = 15):
    if source == "mnac":
        refresh_mnac(library, timeout=timeout)
        return
    key = f"atlas_offset:{'space' if source == 'apod' else topic}"
    offset = int(library.preference(key) or 0)
    if offset < 0:
        return
    if source == "apod":
        try:
            records, exhausted = space_page(BATCH_SIZE, offset + 1, timeout=timeout)
        except HTTPError as error:
            if error.code not in {400, 404} or offset == 0:
                raise
            library.set_preference(key, "-1")
            return
        next_offset = offset + 1
        library.import_records(records, topic="space")
        for grouping in SOURCE_TOPICS["apod"][1:]:
            library.import_records([row for row in records if grouping in space_topics(row.title)],
                                   topic=grouping)
    else:
        records, next_offset, exhausted = museum_page(MUSEUM_QUERIES[topic], BATCH_SIZE, offset,
                                                      timeout=timeout)
        library.import_records(records, topic=topic)
    library.set_preference(key, str(-1 if exhausted else next_offset))


class AllExcluded(ValueError):
    pass


def rotation_order(rows, exclude, weight):
    if len(rows) > 1:
        excluded = exclude if isinstance(exclude, tuple) else (exclude,)
        rows = [row for row in rows if row["id"] not in excluded] or [
            row for row in rows if row["id"] != excluded[-1]]
    if weight == 1:
        return rows
    favorites = [row for row in rows if row["favorite"]]
    if not favorites or len(favorites) == len(rows):
        return rows
    others = [row for row in rows if not row["favorite"]]
    # Choose a pool by total weight, then keep the least-recently-seen order within it.
    if random.randrange(weight * len(favorites) + len(others)) < weight * len(favorites):
        return favorites + others
    return others + favorites


def prepare_collection(library, selection, exclude, stop):
    records = selection.records()
    if not records:
        raise ValueError("Unavailable collection")
    library.import_records(records)
    pairs = ", ".join("(?, ?)" for _ in records)
    params = [v for record in records for v in (record.source, record.source_id)]
    rows = library.db.execute(f"""
        SELECT images.*, favorites.image_id IS NOT NULL AS favorite
        FROM images LEFT JOIN favorites ON favorites.image_id=images.id
        WHERE blocked=0 AND (source, source_id) IN (VALUES {pairs})
        ORDER BY coalesce((SELECT max(id) FROM history WHERE image_id=images.id), 0), random()
    """, params).fetchall()
    if not rows:
        raise AllExcluded("All matching images are excluded")
    deadline = monotonic() + 16
    for row in rotation_order(rows, exclude, library.favorite_weight()):
        if stop is not None and stop.is_set():
            raise CancelledError()
        try:
            remaining = deadline - monotonic()
            if remaining <= 0 and not (library.cache / f"{row['id']}.jpg").is_file():
                continue
            return row, library.prepare(row, timeout=min(8, max(.1, remaining)), stop=stop)
        except (OSError, ValueError, Image.DecompressionBombError):
            continue
    raise ValueError("No available images in this collection")


def prepare_discovery(library: Library, selection: Selection | dict[str, tuple[str, ...]], exclude: int | None, *, stop=None):
    if isinstance(selection, Selection):
        return prepare_collection(library, selection, exclude, stop)
    routes = [(source, topic) for source, topics in selection.items() for topic in topics]
    random.shuffle(routes)
    attempted: set[int] = set()
    errors = []
    deadline = monotonic() + 16
    slow_sources: set[str] = set()

    def check_cancelled():
        if stop is not None and stop.is_set():
            raise CancelledError()

    def try_candidates(*, unseen: bool, cached_only: bool = False):
        check_cancelled()
        for row in library.topic_candidates(routes, exclude, unseen=unseen, cached_only=cached_only):
            check_cancelled()
            if row["id"] in attempted:
                continue
            cached = (library.cache / f"{row['id']}.jpg").is_file()
            if cached_only and not cached:
                continue
            remaining = deadline - monotonic()
            if not cached and (remaining <= 0 or row["source"] in slow_sources):
                continue
            attempted.add(row["id"])
            try:
                path = library.prepare(row, timeout=min(5, max(0.1, remaining)), stop=stop)
            except (OSError, ValueError, Image.DecompressionBombError) as error:
                errors.append(error)
                if isinstance(error, TimeoutError) or isinstance(getattr(error, "reason", None), TimeoutError):
                    slow_sources.add(row["source"])
            else:
                return row, path
        return None

    feeds = list(dict.fromkeys(catalog_feed(source, topic) for source, topic in routes))

    def refresh(feeds_to_load):
        for source, topic in feeds_to_load:
            check_cancelled()
            remaining = deadline - monotonic()
            if remaining <= 0 or source in slow_sources:
                continue
            try:
                refresh_topic(library, source, topic, timeout=min(4, remaining))
            except (OSError, ValueError) as error:
                errors.append(error)
                slow_sources.add(source)

    # A ready image can be displayed without waiting for any catalog server.
    ready = try_candidates(unseen=True, cached_only=True)
    if ready is not None:
        return ready
    # Seed newly selected feeds before drawing remote candidates. Cap archive
    # scans for narrow APOD themes.
    refresh([(source, topic) for source, topic in feeds
             if source == "mnac" or library.preference(f"atlas_offset:{topic}") is None])
    ready = try_candidates(unseen=True)
    if ready is not None:
        return ready
    for _ in range(2):
        refresh(feeds)
        ready = try_candidates(unseen=True)
        if ready is not None:
            return ready

    ready = try_candidates(unseen=False)
    if ready is not None:
        return ready
    if errors:
        raise ValueError(f"No downloadable images: {errors[-1]}") from errors[-1]
    raise ValueError("No other images are available for this Atlas topic.")
