"""Plan one wallpaper change. The caller commits the turn only after desktop success."""

from dataclasses import dataclass
import random


@dataclass(frozen=True)
class Turn:
    """Only a successful first draw of a new cycle clears its selection."""

    reset: tuple[int, ...] = ()


def subject(record, collections):
    """Prefer specific subjects over broad collections such as Christmas."""
    themes = tuple(sorted(tag["id"] for tag in record.get("themes", ())
                          if tag["id"] not in collections.get(record["domain"], ())))
    genre = record.get("genre", {}).get("id")
    photos = tuple(tag["id"] for tag in record.get("facets", {}).get("photo-genre", ()))
    return themes or photos or genre


def rotation_order(rows, exclude, weight, recent, subjects):
    """Return candidates in retry order and the turn to commit on success."""
    ids = {row["id"] for row in rows}
    excluded = exclude if isinstance(exclude, tuple) else (exclude,)
    available = ids - set(excluded) or ids - {excluded[-1]} or ids
    favorites = {row["id"] for row in rows if row["favorite"]}
    if not favorites or favorites == ids:
        weight = 1
    elif len(favorites) == 1:
        # A lone favorite needs a different work between each pair of appearances.
        weight = min(weight, len(ids) - 1)

    quota = {i: weight if i in favorites else 1 for i in ids}
    remaining = {row["id"]: max(0, quota[row["id"]] - row["plays"]) for row in rows}
    turn = Turn()
    if not any(remaining[i] for i in available):
        turn = Turn(tuple(ids))
        remaining = quota

    # Randomly interleave remaining turns. If one work owns over half the turns
    # left, delaying it would force an immediate repeat at the end of the pass.
    total = sum(remaining.values())
    last = {}
    for age, row in enumerate(recent):
        last.setdefault(row["id"], age)
    creators = {row["creator"] for row in recent[:3] if row["creator"]}
    titles = {row["title"].casefold() for row in recent[:12]}
    previous = subjects.get(recent[0]["id"]) if recent else None
    gap = min(100, len(ids) // (2 * weight))

    def rank(row):
        item = row["id"]
        left = remaining[item]
        age = last.get(item, 100)
        if not left:
            # Previously shown originals remain usable when downloads fail.
            return (2, row["plays"] / quota[item], -age, random.random())
        topic = subjects.get(item)
        # The maximum of k independent uniform draws has the distribution U**(1/k).
        return (0 if left * 2 > total else 1, age < gap,
                row["title"].casefold() in titles, row["creator"] in creators,
                bool(topic and topic == previous), -random.random() ** (1 / left))

    return sorted((r for r in rows if r["id"] in available), key=rank), turn
