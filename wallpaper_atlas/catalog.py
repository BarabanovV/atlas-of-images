from dataclasses import dataclass
import json


SOURCE_TOPICS = {
    "cma": ("all_painting", "landscape", "seascape", "still_life", "portrait", "impressionism"),
    "mnac": ("all_painting", "landscape", "seascape", "portrait"),
    "apod": ("space", "deep_space", "solar_system", "milky_way"),
}
SOURCE_NAMES = {
    "cma": "Cleveland Museum of Art",
    "mnac": "Museu Nacional d’Art de Catalunya",
    "apod": "NASA · Astronomy Picture of the Day",
}
@dataclass(frozen=True)
class SourcePreference:
    enabled: bool
    entire_catalog: bool
    topics: tuple[str, ...]


def active_selection(preferences: dict[str, SourcePreference]) -> dict[str, tuple[str, ...]]:
    return {
        source: (SOURCE_TOPICS[source][0],) if preference.entire_catalog else preference.topics
        for source, preference in preferences.items() if preference.enabled
    }


def read_preferences(value: str | None) -> dict[str, SourcePreference]:
    try:
        saved = json.loads(value or "null")
    except ValueError:
        saved = None
    preferences = {}
    for source, (all_topic, *topics) in SOURCE_TOPICS.items():
        entry = saved.get(source) if isinstance(saved, dict) else None
        if isinstance(entry, dict):
            choices = entry.get("topics")
            selected = tuple(topic for topic in topics if isinstance(choices, list) and topic in choices)
            enabled = entry.get("enabled") is True
            entire_catalog = entry.get("entire_catalog") is not False
            preferences[source] = SourcePreference(enabled, entire_catalog or (enabled and not selected), selected)
        else:
            selected = tuple(topic for topic in topics if isinstance(entry, list) and topic in entry)
            entire_catalog = isinstance(entry, list) and all_topic in entry
            preferences[source] = SourcePreference(bool(entire_catalog or selected),
                                                   entire_catalog or not selected, selected or tuple(topics))
    if not any(preference.enabled for preference in preferences.values()):
        return {source: SourcePreference(True, True, topics[1:]) for source, topics in SOURCE_TOPICS.items()}
    return preferences
