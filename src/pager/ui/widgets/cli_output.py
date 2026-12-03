"""Entwicklermodus: rohe Ausgabe der arbeitenden Agenten („CLI“), je Agent in einem eigenen Fenster.

Während eines Laufs arbeiten ggf. mehrere Agenten nacheinander: je große PDF ein Hilfs-Agent, danach
der Agent für den abschließenden Auftrag. :class:`CliOutputs` sammelt die Rohdaten aller Agenten ab
Laufbeginn – ein Klick auf „CLI“ öffnet also auch nachträglich den vollständigen Verlauf. Agenten,
die erst nach dem Klick starten, bekommen automatisch ein eigenes Fenster.

Angezeigt wird, was über die Leitung geht: bei ACP die JSON-RPC-Nachrichten (→ an den Agenten,
← vom Agenten, ! Fehlerausgabe), bei der Copilot CLI der Textstrom des Prozesses.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from PySide6.QtCore import QObject, QPoint, Qt
from PySide6.QtGui import QFont, QFontDatabase, QGuiApplication, QTextCursor
from PySide6.QtWidgets import QHBoxLayout, QPlainTextEdit, QVBoxLayout, QWidget

from pager.ui import devmode
from pager.ui.theme import app_icon
from pager.ui.widgets.common import button, label

MAIN_AGENT = "main"  # Schlüssel des Agenten für den abschließenden Auftrag
MAX_ENTRIES = 20000  # je Agent; ältere Einträge fallen weg
PREFIX = {"out": "→ ", "in": "← ", "stderr": "! "}  # „stdout“: Textstrom ohne Präfix


@dataclass
class _Agent:
    title: str
    entries: list[tuple[str, str]] = field(default_factory=list)
    running: bool = True
    window: CliWindow | None = None


def _mono() -> QFont:
    font = QFontDatabase.systemFont(QFontDatabase.FixedFont)
    font.setPointSizeF(max(9.0, font.pointSizeF() * 0.95))
    return font


class CliWindow(QWidget):
    """Eigenes Fenster mit der rohen Ausgabe eines Agenten."""

    def __init__(self, title: str, parent: QWidget | None = None):
        super().__init__(parent, Qt.Window)
        self.setObjectName("CliWindow")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setWindowIcon(app_icon())
        self.resize(820, 520)
        self.setMinimumSize(420, 260)
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 16)
        root.setSpacing(10)

        head = QHBoxLayout()
        head.setSpacing(10)
        head.addWidget(label("CLI", "DevBadge"))
        self.title = label("", "H3")
        head.addWidget(self.title)
        self.state = label("", "CliState")
        head.addWidget(self.state)
        head.addStretch()
        self.wrap_btn = button("Zeilenumbruch", "ghost", "Lange Zeilen umbrechen")
        self.wrap_btn.setCheckable(True)
        self.wrap_btn.toggled.connect(self._wrap)
        self.copy_btn = button("Kopieren", "ghost", "Gesamte Ausgabe in die Zwischenablage kopieren")
        self.copy_btn.clicked.connect(self.copy)
        for b in (self.wrap_btn, self.copy_btn):
            devmode.mark(b)
            head.addWidget(b)
        root.addLayout(head)

        self.view = QPlainTextEdit()
        self.view.setObjectName("CliOutput")
        self.view.setReadOnly(True)
        self.view.setFont(_mono())
        self.view.setMaximumBlockCount(MAX_ENTRIES)
        self.view.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.view.setPlaceholderText("Noch keine Ausgabe – der Agent ist noch nicht gestartet.")
        root.addWidget(self.view, 1)
        self.set_title(title)
        self.set_running(True)

    # ---- Inhalt --------------------------------------------------------------
    def set_title(self, title: str) -> None:
        self.title.setText(title)
        self.setWindowTitle(f"CLI – {title}")

    def set_running(self, running: bool) -> None:
        self.state.setText("● arbeitet" if running else "beendet")
        self.state.setProperty("running", running)
        devmode.repolish(self.state)

    def append(self, direction: str, text: str) -> None:
        bar = self.view.verticalScrollBar()
        follow = bar.value() >= bar.maximum() - 4
        if direction == "stdout":  # Textstrom: genau so, wie er ankommt
            cursor = self.view.textCursor()
            cursor.movePosition(QTextCursor.End)
            cursor.insertText(text)
        else:
            self.view.appendPlainText(PREFIX.get(direction, "  ") + text)
        if follow:
            bar.setValue(bar.maximum())

    def text(self) -> str:
        return self.view.toPlainText()

    def copy(self) -> None:
        QGuiApplication.clipboard().setText(self.text())

    def _wrap(self, on: bool) -> None:
        self.view.setLineWrapMode(QPlainTextEdit.WidgetWidth if on else QPlainTextEdit.NoWrap)


class CliOutputs(QObject):
    """Rohdaten aller Agenten eines Laufs und ihre CLI-Fenster (ein Fenster je Agent)."""

    def __init__(self, host: QWidget):
        super().__init__(host)
        self.host = host
        self.agents: dict[str, _Agent] = {}
        self.following = False  # nach „CLI“: neue Agenten öffnen ihr Fenster selbst
        devmode.bind(self, lambda on: on or self.close_windows())

    # ---- Lauf ------------------------------------------------------------------
    def reset(self, main_title: str) -> None:
        """Neuer Lauf: Fenster des vorigen Laufs schließen, Agent für den Auftrag vormerken."""
        for agent in self.agents.values():
            if agent.window is not None:
                agent.window.close()
                agent.window.deleteLater()
        self.agents = {MAIN_AGENT: _Agent(main_title)}
        self.following = False

    def feed(self, key: str, title: str, direction: str, text: str) -> None:
        agent = self.agents.get(key)
        if agent is None:
            agent = self.agents[key] = _Agent(title)
        elif title and title != agent.title:
            agent.title = title
            if agent.window is not None:
                agent.window.set_title(title)
        agent.running = True
        agent.entries.append((direction, text))
        if len(agent.entries) > MAX_ENTRIES:
            del agent.entries[: len(agent.entries) - MAX_ENTRIES]
        if agent.window is not None:
            agent.window.set_running(True)
            agent.window.append(direction, text)
        elif self.following and devmode.enabled():
            self._open(key)

    def close_agent(self, key: str) -> None:
        """Agent ist fertig (Fenster bleibt offen, zeigt „beendet“)."""
        if agent := self.agents.get(key):
            agent.running = False
            if agent.window is not None:
                agent.window.set_running(False)

    def finish(self) -> None:
        for key in self.agents:
            self.close_agent(key)

    # ---- Fenster ---------------------------------------------------------------
    def open_all(self) -> None:
        """„CLI“: je Agent des Laufs ein Fenster öffnen bzw. nach vorn holen."""
        if not devmode.enabled():
            return
        self.following = True
        if not self.agents:
            self.agents[MAIN_AGENT] = _Agent("Agent")
        for key in self.agents:
            self._open(key)

    def windows(self) -> list[CliWindow]:
        return [a.window for a in self.agents.values() if a.window is not None]

    def close_windows(self) -> None:
        self.following = False
        for window in self.windows():
            window.close()

    def _open(self, key: str) -> None:
        agent = self.agents[key]
        if agent.window is None:
            agent.window = CliWindow(agent.title, self.host)
            for direction, text in agent.entries:
                agent.window.append(direction, text)
            agent.window.set_running(agent.running)
            n = len(self.windows()) - 1  # versetzt übereinander, damit alle sichtbar sind
            top = self.host.window().frameGeometry().topLeft()
            agent.window.move(top + QPoint(80 + 36 * n, 80 + 36 * n))
        agent.window.show()
        agent.window.raise_()
        agent.window.activateWindow()
