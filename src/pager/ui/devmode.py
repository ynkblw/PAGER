"""Entwicklermodus: blendet Protokolle, Prompt-Vorschau, ACP-Rohdaten, CLI-Fenster und die Freigaben-Auswahl ein.

Ein einziger Schalter für die ganze Oberfläche. Widgets melden sich mit :func:`bind` an und werden
sofort sowie bei jeder Änderung (Einstellungen → Entwicklermodus) aktualisiert.

Erkennungsfarbe ist **Lila**: Entwickleroptionen werden mit :func:`mark` gekennzeichnet (Eigenschaft
``dev``); das Stylesheet (``ui/theme.py``, Abschnitt „Entwicklermodus“) färbt Rahmen und Schrift lila.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtWidgets import QWidget


class _DevMode(QObject):
    changed = Signal(bool)

    def __init__(self):
        super().__init__()
        self.enabled = False


_state: _DevMode | None = None


def _get() -> _DevMode:
    global _state
    if _state is None:
        _state = _DevMode()
    return _state


def enabled() -> bool:
    return _get().enabled


def set_enabled(on: bool) -> None:
    state = _get()
    if state.enabled != bool(on):
        state.enabled = bool(on)
        state.changed.emit(state.enabled)


class _Binding(QObject):
    """Hängt am Empfänger; wird mit ihm gelöscht, Qt trennt die Verbindung dann selbst."""

    def __init__(self, receiver: QObject, callback: Callable[[bool], None]):
        super().__init__(receiver)
        self._callback = callback

    @Slot(bool)
    def notify(self, on: bool) -> None:
        self._callback(on)


def bind(receiver: QObject, callback: Callable[[bool], None]) -> None:
    """Ruft ``callback(enabled)`` sofort und bei jeder Änderung auf, solange ``receiver`` lebt."""
    binding = _Binding(receiver, callback)
    _get().changed.connect(binding.notify)
    callback(enabled())


def repolish(widget: QWidget) -> None:
    widget.style().unpolish(widget)
    widget.style().polish(widget)


def mark(*widgets: QWidget | None) -> None:
    """Kennzeichnet Entwickleroptionen lila (Stylesheet-Eigenschaft ``dev="true"``)."""
    for widget in widgets:
        if widget is not None:
            widget.setProperty("dev", True)
            repolish(widget)


def is_marked(widget: QWidget) -> bool:
    return bool(widget.property("dev"))
