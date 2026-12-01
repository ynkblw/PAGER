"""Entwicklerprotokoll: was PAGER und der Agent während eines Vorgangs tun (nur im Entwicklermodus sichtbar).

Zeigt Arbeitsschritte des Agenten (Werkzeugaufrufe, ein Eintrag je Aufruf, Status wird aktualisiert)
sowie Meldungen von PAGER selbst (Prompt erstellt, Agent verbunden, Lauf beendet …).
"""

from __future__ import annotations

import time

from PySide6.QtCore import Qt, QVariantAnimation
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QFrame, QHBoxLayout, QListWidget, QListWidgetItem, QPushButton, QVBoxLayout

from pager.agent.events import ToolCall
from pager.ui import devmode
from pager.ui.motion import EASE, NORMAL
from pager.ui.widgets.common import label

STATUS_ICONS = {"completed": "✓", "failed": "✕"}  # sonst: läuft
KIND_ICONS = {
    "read": "📖", "edit": "✏️", "delete": "🗑", "move": "📦", "search": "🔎", "execute": "⚙️",
    "think": "💭", "fetch": "🌐",
}


class ActivityLog(QFrame):
    """Dunkles, einklappbares Protokoll. Erscheint nur im Entwicklermodus und sobald es Einträge gibt."""

    LIST_HEIGHT = 150

    def __init__(self, title: str = "Protokoll"):
        super().__init__()
        self.setObjectName("DevLog")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 8, 8, 8)
        lay.setSpacing(4)
        head = QHBoxLayout()
        head.setSpacing(8)
        head.addWidget(label("🛠", "DevLogTitle"))
        head.addWidget(label(title, "DevLogTitle"))
        self.count = label("", "Faint")
        head.addWidget(self.count)
        head.addStretch()
        copy = QPushButton("Kopieren")
        copy.setObjectName("DevLogButton")
        copy.setCursor(Qt.PointingHandCursor)
        copy.setToolTip("Protokoll in die Zwischenablage kopieren")
        copy.clicked.connect(self.copy)
        head.addWidget(copy)
        self.fold = QPushButton("▾")
        self.fold.setObjectName("DevLogButton")
        self.fold.setCursor(Qt.PointingHandCursor)
        self.fold.setToolTip("Ein-/ausklappen")
        self.fold.clicked.connect(self.toggle)
        head.addWidget(self.fold)
        lay.addLayout(head)

        self.list = QListWidget()
        self.list.setObjectName("DevLogList")
        self.list.setFixedHeight(self.LIST_HEIGHT)
        self.list.setFocusPolicy(Qt.NoFocus)
        self.list.setSelectionMode(QListWidget.NoSelection)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.setTextElideMode(Qt.ElideMiddle)  # lange Pfade in der Mitte kürzen (Tooltip zeigt alles)
        lay.addWidget(self.list)

        self._anim = QVariantAnimation(self, duration=NORMAL, easingCurve=EASE)
        self._anim.valueChanged.connect(lambda v: self.list.setFixedHeight(int(v)))
        self._anim.finished.connect(lambda: self.list.setVisible(self.list.height() > 0))
        self._items: dict[str, tuple[QListWidgetItem, str, str]] = {}  # id → (Eintrag, Titel, Art)
        self._t0 = time.monotonic()
        self._dev = False
        devmode.bind(self, self._on_devmode)

    # ---- Inhalt ------------------------------------------------------------
    def start_run(self) -> None:
        self.list.clear()
        self._items.clear()
        self._t0 = time.monotonic()
        self._update()

    def _stamp(self) -> str:
        secs = int(time.monotonic() - self._t0)
        return f"{secs // 60:02d}:{secs % 60:02d}"

    def note(self, text: str, icon: str = "•") -> None:
        """Meldung von PAGER (z. B. „Prompt erstellt“)."""
        item = QListWidgetItem(f"{self._stamp()}  {icon}  {text}")
        item.setToolTip(text)
        self.list.addItem(item)
        self._update()

    def add(self, event: ToolCall) -> None:
        item, title, kind = self._items.get(event.tool_call_id, (None, "", ""))
        title, kind = event.title or title or "Arbeitsschritt", event.kind or kind
        if item is None:
            item = QListWidgetItem()
            item.setData(Qt.UserRole, self._stamp())
            self.list.addItem(item)
        self._items[event.tool_call_id] = (item, title, kind)
        icon = STATUS_ICONS.get(event.status, "…")
        item.setText(f"{item.data(Qt.UserRole)}  {icon}  {KIND_ICONS.get(kind, '🔧')}  {title}")
        item.setToolTip("\n\n".join(t for t in (title, event.detail) if t))
        self._update()

    def finish(self) -> None:
        """Vorgang beendet: offene Einträge nicht mehr als „läuft“ anzeigen."""
        for item, title, kind in self._items.values():
            if "  …  " in item.text():
                item.setText(f"{item.data(Qt.UserRole)}  •  {KIND_ICONS.get(kind, '🔧')}  {title}")

    def text(self) -> str:
        return "\n".join(self.list.item(i).text() for i in range(self.list.count()))

    def copy(self) -> None:
        QGuiApplication.clipboard().setText(self.text())

    # ---- Darstellung ----------------------------------------------------------
    def toggle(self) -> None:
        opening = not self.list.isVisible() or self.list.height() == 0
        self._anim.stop()
        self._anim.setStartValue(self.list.height() if self.list.isVisible() else 0)
        self._anim.setEndValue(self.LIST_HEIGHT if opening else 0)
        self.list.setVisible(True)
        self.fold.setText("▾" if opening else "▸")
        self._anim.start()

    def _on_devmode(self, on: bool) -> None:
        self._dev = on
        self._update()

    def _update(self) -> None:
        n = self.list.count()
        self.count.setText(f"{n} Einträge" if n != 1 else "1 Eintrag")
        self.setHidden(not (self._dev and n > 0))
        if n:
            self.list.scrollToBottom()
