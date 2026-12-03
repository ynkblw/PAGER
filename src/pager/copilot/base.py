"""Gemeinsame Schnittstelle für automatische Backends (KI-Agent über ACP, Copilot CLI, Demo).

Der Standard-Modus „Copilot Chat“ ist bewusst kein Backend: Dort übergibt der Nutzer den
Prompt selbst per Zwischenablage (siehe ``ui/pages/handoff.py``).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


class BackendError(Exception):
    """Fehler beim Ausführen (Meldung wird dem Nutzer angezeigt)."""


class RunCancelled(Exception):
    pass


@dataclass
class RunRequest:
    workspace: Path
    prompt_file: str
    workflow_id: str
    workflow_name: str
    answers: dict[str, Any] = field(default_factory=dict)
    display: list[tuple[str, str]] = field(default_factory=list)  # (Frage, Antwort) für Demo
    result_files: bool = False  # Rückgabe „nur Dateien“ (Demo legt dann eine Beispieldatei an)


@dataclass
class BackendStatus:
    ok: bool
    message: str


class RunHandle(ABC):
    #: Wird bei Freigabe-Anfragen des Agenten aufgerufen (aus dem Hintergrund-Thread). Ohne
    #: Handler lehnt das ACP-Backend Werkzeuge ab.
    permission_handler = None
    #: Wird bei jedem Arbeitsschritt des Agenten (``ToolCall``) aufgerufen, damit die Oberfläche
    #: zeigt, dass er arbeitet – auch wenn noch kein Antworttext kommt.
    activity_handler = None
    #: Wird mit kurzen Meldungen für das Entwicklerprotokoll aufgerufen (z. B. „Verbunden: …“).
    log_handler = None
    #: Wird mit der rohen Ausgabe des Agenten aufgerufen: ``raw_handler(richtung, text)``. Richtung
    #: ``out`` (an den Agenten), ``in`` (ACP-Nachricht vom Agenten), ``stdout`` (Textstrom einer CLI),
    #: ``stderr``. Für die CLI-Fenster im Entwicklermodus.
    raw_handler = None

    def log(self, text: str) -> None:
        if self.log_handler:
            self.log_handler(text)

    def raw(self, direction: str, text: str) -> None:
        if self.raw_handler:
            try:
                self.raw_handler(direction, text)
            except Exception:  # noqa: BLE001 – die Anzeige darf den Lauf nie stören
                pass

    @property
    def written_paths(self) -> list[str]:
        """Dateien, die der Agent laut seinen Werkzeugaufrufen geschrieben hat."""
        return []

    @abstractmethod
    def stream(self) -> Iterator[str]:
        """Liefert die Antwort in Text-Stücken. Wirft ``BackendError`` oder ``RunCancelled``."""

    @abstractmethod
    def cancel(self) -> None:
        """Bricht den Lauf ab (thread-sicher)."""


class Backend(ABC):
    key: str = ""

    @abstractmethod
    def check(self) -> BackendStatus: ...

    @abstractmethod
    def start(self, request: RunRequest) -> RunHandle: ...
