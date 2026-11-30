"""Arbeitsschritte des Agenten während eines Laufs (Werkzeugaufrufe), damit sichtbar ist, dass er arbeitet."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QListWidget, QListWidgetItem

from pager.agent.events import ToolCall

STATUS_ICONS = {"completed": "✅", "failed": "❌"}  # sonst: läuft
KIND_ICONS = {
    "read": "📖", "edit": "✏️", "delete": "🗑", "move": "📦", "search": "🔎", "execute": "⚙️",
    "think": "💭", "fetch": "🌐",
}


class ActivityLog(QListWidget):
    """Kompakte Liste der Werkzeugaufrufe; ein Eintrag je Aufruf, Status wird aktualisiert."""

    def __init__(self):
        super().__init__()
        self.setObjectName("ActivityLog")
        self.setMaximumHeight(150)
        self.setFocusPolicy(Qt.NoFocus)
        self.setSelectionMode(QListWidget.NoSelection)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setTextElideMode(Qt.ElideMiddle)  # lange Pfade in der Mitte kürzen (Tooltip zeigt alles)
        self._items: dict[str, tuple[QListWidgetItem, str, str]] = {}  # id → (Eintrag, Titel, Art)
        self.hide()

    def start_run(self) -> None:
        self.clear()
        self._items.clear()
        self.hide()

    def add(self, event: ToolCall) -> None:
        item, title, kind = self._items.get(event.tool_call_id, (None, "", ""))
        title, kind = event.title or title or "Arbeitsschritt", event.kind or kind
        if item is None:
            item = QListWidgetItem()
            self.addItem(item)
        self._items[event.tool_call_id] = (item, title, kind)
        icon = STATUS_ICONS.get(event.status, "⏳")
        item.setText(f"{icon}  {KIND_ICONS.get(kind, '🔧')}  {title}")
        item.setToolTip("\n\n".join(t for t in (title, event.detail) if t))
        self.show()
        self.scrollToBottom()

    def finish(self) -> None:
        """Lauf beendet: offene Einträge nicht mehr als „läuft“ anzeigen."""
        for item, title, kind in self._items.values():
            if item.text().startswith("⏳"):
                item.setText(f"•  {KIND_ICONS.get(kind, '🔧')}  {title}")
