"""Entwicklermodus: blendet Protokolle, Prompt-Vorschau, ACP-Rohdaten und die Freigaben-Auswahl ein.

Ein einziger Schalter für die ganze Oberfläche. Widgets melden sich mit :func:`bind` an und werden
sofort sowie bei jeder Änderung (Einstellungen → Entwicklermodus) aktualisiert.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QObject, Signal, Slot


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
