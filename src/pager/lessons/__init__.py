"""Lessons-Learned-Bibliothek: Korrekturen am KI-Agenten sammeln, prüfen und wieder abrufen.

* ``store``      – Datenbank (SQLite + FTS5) mit Lessons, Tags und Vorkommen
* ``mcp_server`` – MCP-Server „lessons“, über den der Agent Lessons abruft und Korrekturen meldet
* ``provision``  – bindet Server, Skill und Hinweis automatisch in jede Agent-Sitzung ein

Der Agent schlägt vor, der Mensch bestätigt: Über MCP lassen sich nur Entwürfe anlegen und bestätigte
Lessons abrufen. Bestätigen, Bearbeiten und Löschen gibt es nur in der Oberfläche von PAGER.
"""

from pager.lessons.store import (
    SORTS, SOURCES, STATUSES, Lesson, LessonError, LessonStore, default_store, format_compact,
)

__all__ = [
    "SORTS", "SOURCES", "STATUSES", "Lesson", "LessonError", "LessonStore", "default_store", "format_compact",
]
