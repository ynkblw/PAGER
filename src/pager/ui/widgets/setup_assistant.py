"""Einrichtungsassistent (Einstellungen → „Einrichtung starten“), angelehnt an die Einrichtung von macOS.

Ablauf: Willkommen → KI-Agent wählen (nur im Entwicklermodus) → GHE-Adresse → automatischer Test.
Ohne Entwicklermodus wird die GitHub Copilot CLI über ACP eingerichtet. Weitere Optionen gibt es im
Assistenten bewusst nicht – alles Weitere bleibt in den Einstellungen.
"""

from __future__ import annotations

import tempfile
import threading
from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QVBoxLayout, QWidget,
)

from pager.agent import profiles as P
from pager.config import Settings
from pager.ui import devmode
from pager.ui.motion import AnimatedStack, PageDots, ResultBadge, Spinner, fade_in
from pager.ui.theme import RESOURCES, C
from pager.ui.widgets.common import button, clear_layout, label, set_prop

DEFAULT_AGENT = "copilot"  # ohne Entwicklermodus: GitHub Copilot CLI über ACP
TEST_TIMEOUT_S = 120
CHOICES = {
    "copilot": ("🧑‍✈️", "GitHub Copilot CLI", "Copilot direkt über ACP („copilot --acp“) – mit eurer "
                                               "GitHub-Enterprise-Anmeldung."),
    "claude-code": ("✳️", "Claude Code", "Claude Code über den ACP-Adapter „claude-agent-acp“ – nutzt die "
                                         "installierte Claude Code CLI."),
}


def normalize_host(text: str) -> str:
    """``firma.ghe.com`` → ``https://firma.ghe.com`` (leer bleibt leer = github.com)."""
    host = text.strip().rstrip("/")
    if host and "://" not in host:
        host = "https://" + host
    return host


class _Signals(QObject):
    checks = Signal(int, list)  # Durchlauf, Prüfergebnisse
    tested = Signal(int, bool, str)  # Durchlauf, ok, Meldung


def _page(title: str, text: str = "") -> tuple[QWidget, QVBoxLayout]:
    page = QWidget()
    lay = QVBoxLayout(page)
    lay.setContentsMargins(56, 64, 56, 12)
    lay.setSpacing(10)
    head = label(title, "Hero")
    head.setAlignment(Qt.AlignCenter)
    head.setWordWrap(True)
    lay.addWidget(head)
    if text:
        sub = label(text, "Muted", wrap=True)
        sub.setAlignment(Qt.AlignCenter)
        lay.addWidget(sub)
    lay.addSpacing(18)
    return page, lay


class ChoiceCard(QFrame):
    clicked = Signal(str)

    def __init__(self, key: str):
        super().__init__()
        self.key = key
        self.setObjectName("ChoiceCard")
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(190)
        icon, title, text = CHOICES[key]
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 22, 20, 18)
        lay.setSpacing(8)
        ic = label(icon, "ChoiceIcon")
        ic.setAlignment(Qt.AlignCenter)
        lay.addWidget(ic)
        t = label(title, "H2")
        t.setAlignment(Qt.AlignCenter)
        lay.addWidget(t)
        d = label(text, "Faint", wrap=True)
        d.setAlignment(Qt.AlignCenter)
        lay.addWidget(d)
        lay.addStretch()

    def set_selected(self, on: bool) -> None:
        set_prop(self, "selected", on)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit(self.key)
        super().mouseReleaseEvent(event)


class SetupAssistant(QDialog):
    """Führt in wenigen Schritten zu einer funktionierenden Verbindung. Speichert erst bei „Fertig“."""

    completed = Signal()

    def __init__(self, settings: Settings, parent: QWidget | None = None):
        super().__init__(parent)
        self.settings = settings
        self.setObjectName("Assistant")
        self.setWindowTitle("PAGER einrichten")
        self.setModal(True)
        self.setFixedSize(720, 600)
        self.setStyleSheet(f"#Assistant {{ background: {C['surface']}; }}")
        self.dev = devmode.enabled()
        self.agent = settings.agent if self.dev and settings.agent in CHOICES else DEFAULT_AGENT
        self._run = 0  # Testdurchlauf (ältere Ergebnisse verwerfen)
        self._ok: bool | None = None
        self.signals = _Signals(self)
        self.signals.checks.connect(self._on_checks)
        self.signals.tested.connect(self._on_tested)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        self.stack = AnimatedStack()
        root.addWidget(self.stack, 1)

        self.pages: list[str] = ["welcome", *(["agent"] if self.dev else []), "host", "test"]
        builders = {"welcome": self._build_welcome, "agent": self._build_agent, "host": self._build_host,
                    "test": self._build_test}
        for key in self.pages:
            self.stack.addWidget(builders[key]())

        foot = QFrame()
        foot.setObjectName("AssistantFoot")
        fl = QHBoxLayout(foot)
        fl.setContentsMargins(28, 16, 28, 16)
        self.dots = PageDots()
        self.dots.set_count(len(self.pages))
        fl.addWidget(self.dots, 0, Qt.AlignVCenter)
        fl.addStretch()
        self.back_btn = button("Zurück", "ghost")
        self.back_btn.clicked.connect(self._back)
        fl.addWidget(self.back_btn)
        self.retry_btn = button("Erneut testen")
        self.retry_btn.clicked.connect(self._start_test)
        fl.addWidget(self.retry_btn)
        self.next_btn = button("Weiter", "large")
        self.next_btn.setMinimumWidth(150)
        self.next_btn.setDefault(True)
        self.next_btn.clicked.connect(self._next)
        fl.addWidget(self.next_btn)
        root.addWidget(foot)
        self._update_nav()

    # ---- Seiten --------------------------------------------------------------
    def _build_welcome(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(64, 40, 64, 12)
        lay.setSpacing(12)
        lay.addStretch(1)
        icon = QLabel()
        icon.setAlignment(Qt.AlignCenter)
        pix = QPixmap(str(RESOURCES / "app-icon.png"))
        if not pix.isNull():
            ratio = self.devicePixelRatioF()
            pix = pix.scaledToWidth(int(112 * ratio), Qt.SmoothTransformation)
            pix.setDevicePixelRatio(ratio)
            icon.setPixmap(pix)
        lay.addWidget(icon)
        lay.addSpacing(8)
        title = label("Willkommen bei PAGER", "Hero")
        title.setAlignment(Qt.AlignCenter)
        lay.addWidget(title)
        text = label("In wenigen Schritten verbindest du PAGER mit deinem KI-Agenten. "
                     "Zum Schluss prüft PAGER die Verbindung automatisch.", "Muted", wrap=True)
        text.setAlignment(Qt.AlignCenter)
        lay.addWidget(text)
        lay.addStretch(2)
        return page

    def _build_agent(self) -> QWidget:
        page, lay = _page("Wähle deinen KI-Agenten",
                          "PAGER spricht über das Agent Client Protocol (ACP) mit dem Agenten.")
        row = QHBoxLayout()
        row.setSpacing(16)
        self.cards: dict[str, ChoiceCard] = {}
        for key in CHOICES:
            card = ChoiceCard(key)
            card.clicked.connect(self._choose)
            row.addWidget(card)
            self.cards[key] = card
        lay.addLayout(row)
        lay.addStretch()
        self._choose(self.agent)
        return page

    def _build_host(self) -> QWidget:
        page, lay = _page("GitHub-Enterprise-Adresse",
                          "Die Adresse eurer GitHub-Enterprise-Instanz. Leer lassen, wenn ihr github.com nutzt.")
        self.host = QLineEdit(self.settings.ghe_host)
        self.host.setObjectName("BigInput")
        self.host.setPlaceholderText("https://<instanz>.ghe.com")
        self.host.setClearButtonEnabled(True)
        self.host.textChanged.connect(self._update_host_hint)
        self.host.returnPressed.connect(self._next)
        lay.addWidget(self.host)
        self.host_hint = label("", "Faint", wrap=True)
        self.host_hint.setAlignment(Qt.AlignCenter)
        lay.addWidget(self.host_hint)
        lay.addStretch()
        self._update_host_hint()
        return page

    def _build_test(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(56, 56, 56, 12)
        lay.setSpacing(10)
        top = QHBoxLayout()
        top.addStretch()
        self.spinner = Spinner(44)
        self.badge = ResultBadge(64)
        top.addWidget(self.spinner)
        top.addWidget(self.badge)
        top.addStretch()
        lay.addLayout(top)
        lay.addSpacing(6)
        self.test_title = label("Verbindung wird getestet", "Hero")
        self.test_title.setAlignment(Qt.AlignCenter)
        self.test_title.setWordWrap(True)
        lay.addWidget(self.test_title)
        self.test_text = label("", "Muted", wrap=True)
        self.test_text.setAlignment(Qt.AlignCenter)
        self.test_text.setTextInteractionFlags(Qt.TextSelectableByMouse)
        lay.addWidget(self.test_text)
        lay.addSpacing(8)
        self.rows = QVBoxLayout()
        self.rows.setSpacing(6)
        lay.addLayout(self.rows)
        lay.addStretch()
        return page

    # ---- Navigation -------------------------------------------------------------
    def _key(self) -> str:
        return self.pages[self.stack.currentIndex()]

    def _go(self, index: int) -> None:
        direction = 1 if index > self.stack.currentIndex() else -1
        self.stack.slide_to(index, direction)
        self.dots.set_index(index)
        self._update_nav()
        if self._key() == "host":
            QTimer.singleShot(280, self.host.setFocus)
        elif self._key() == "test":
            self._start_test()

    def _next(self) -> None:
        if self._key() == "test":
            if self._ok is not None:
                self._finish()
            return
        self._go(self.stack.currentIndex() + 1)

    def _back(self) -> None:
        if self.stack.currentIndex() > 0:
            self._run += 1  # laufenden Test ignorieren
            self._go(self.stack.currentIndex() - 1)

    def _update_nav(self) -> None:
        key = self._key()
        self.back_btn.setVisible(self.stack.currentIndex() > 0)
        self.retry_btn.setVisible(key == "test" and self._ok is False)
        if key == "welcome":
            self.next_btn.setText("Los geht’s")
        elif key == "host":
            self.next_btn.setText("Testen")
        elif key == "test":
            self.next_btn.setText("Fertig" if self._ok else "Trotzdem übernehmen")
            self.next_btn.setEnabled(self._ok is not None)
        else:
            self.next_btn.setText("Weiter")
        if key != "test":
            self.next_btn.setEnabled(True)

    def _choose(self, key: str) -> None:
        self.agent = key
        for k, card in self.cards.items():
            card.set_selected(k == key)

    def _update_host_hint(self) -> None:
        host = normalize_host(self.host.text())
        if host:
            self.host_hint.setText(f"Anmeldung bei {host} · Copilot Chat: {host}/copilot")
        else:
            self.host_hint.setText("Es wird github.com verwendet.")

    # ---- Test --------------------------------------------------------------------
    def _snapshot(self) -> Settings:
        return replace(self.settings, backend="acp", agent=self.agent, ghe_host=normalize_host(self.host.text()))

    def _start_test(self) -> None:
        self._run += 1
        run = self._run
        self._ok = None
        clear_layout(self.rows)
        self.badge.hide()
        self.spinner.start()
        self.spinner.show()
        self.test_title.setText("Verbindung wird getestet")
        self.test_text.setText(f"{CHOICES[self.agent][1]} wird geprüft …")
        self._update_nav()
        snap = self._snapshot()

        def work():
            try:
                checks = P.run_checks(snap)
                self.signals.checks.emit(run, checks)
                if any(c.state == "error" for c in checks):
                    return
                ok, message = P.test_connection(snap, Path(tempfile.mkdtemp(prefix="pager-setup-")),
                                               timeout=TEST_TIMEOUT_S)
                self.signals.tested.emit(run, ok, message)
            except RuntimeError:  # Assistent inzwischen geschlossen
                pass
            except Exception as exc:  # noqa: BLE001 – Fehler anzeigen statt verschlucken
                try:
                    self.signals.tested.emit(run, False, f"{type(exc).__name__}: {exc}")
                except RuntimeError:
                    pass

        threading.Thread(target=work, daemon=True).start()

    def _on_checks(self, run: int, checks: list) -> None:
        if run != self._run:
            return
        icons = {"ok": "✓", "warn": "!", "error": "✕", "info": "i"}
        colors = {"ok": C["success"], "warn": C["warning"], "error": C["danger"], "info": C["faint"]}
        for i, check in enumerate(checks):
            row = QFrame()
            row.setObjectName("CheckRow")
            rl = QHBoxLayout(row)
            rl.setContentsMargins(14, 8, 14, 8)
            rl.setSpacing(12)
            mark = label(icons.get(check.state, "•"))
            mark.setFixedWidth(16)
            mark.setAlignment(Qt.AlignCenter)
            mark.setStyleSheet(f"color: {colors.get(check.state, C['faint'])}; font-weight: 700;")
            rl.addWidget(mark, 0, Qt.AlignTop)
            texts = QVBoxLayout()
            texts.setSpacing(1)
            texts.addWidget(label(check.title, "H3"))
            detail = label(check.detail, "Faint", wrap=True)
            detail.setTextInteractionFlags(Qt.TextSelectableByMouse)
            texts.addWidget(detail)
            rl.addLayout(texts, 1)
            self.rows.addWidget(row)
            fade_in(row, 260, delay=70 * i)
        errors = [c for c in checks if c.state == "error"]
        if errors:
            self._show_result(False, "Es fehlt noch etwas. Hilfe zum Installieren und Anmelden findest du in "
                                     "den Einstellungen unter „Verbindung zur KI“.")
        else:
            self.test_text.setText("Agent wird gestartet und eine Sitzung geöffnet …")

    def _on_tested(self, run: int, ok: bool, message: str) -> None:
        if run != self._run:
            return
        self._show_result(ok, message)

    def _show_result(self, ok: bool, message: str) -> None:
        self._ok = ok
        self.spinner.stop()
        self.spinner.hide()
        self.badge.show()
        self.badge.play(ok)
        self.test_title.setText("Alles bereit" if ok else "Noch nicht verbunden")
        self.test_text.setText(message)
        fade_in(self.test_title, 300)
        self._update_nav()

    # ---- Abschluss -----------------------------------------------------------------
    def _finish(self) -> None:
        s = self.settings
        s.backend = "acp"
        s.agent = self.agent
        s.ghe_host = normalize_host(self.host.text())
        s.setup_done = True
        self._run += 1
        self.completed.emit()
        self.accept()

    def reject(self) -> None:
        self._run += 1  # laufenden Test verwerfen
        super().reject()
