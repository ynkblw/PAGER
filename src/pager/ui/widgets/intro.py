"""Einführung (Einstellungen → „Einführung starten“): im Stil der Einrichtung von macOS/iOS.

Zwei Teile:

1. **IntroAssistant** – ein Dialog mit wenigen ruhigen Seiten: Willkommen → So läuft ein Workflow →
   Verbindung zur KI (bestehende behalten, KI-Agent einrichten über den Einrichtungsassistenten oder
   Demo-Modus) → ersten Workflow wählen → Los geht’s.
2. **CoachBanner** – der Begleiter für den ersten Durchlauf: Ein Hinweis oben auf Startseite,
   Workflow, Lauf und Übergabe erklärt, was gerade zu tun ist (Fragen beantworten, prüfen & starten,
   der Agent arbeitet, Ergebnis speichern). Gesteuert vom Hauptfenster (``MainWindow._tour_stage``).
   Am Ende „Einführung abschließen“ – PAGER merkt sich das (Einstellung ``intro_done``).
"""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QDialog, QFrame, QHBoxLayout, QLabel, QScrollArea, QSizePolicy, QVBoxLayout, QWidget,
)

from pager.config import Settings
from pager.core.workflow import Workflow
from pager.ui.motion import AnimatedStack, PageDots, fade_in
from pager.ui.theme import RESOURCES, C
from pager.ui.widgets.common import FlexLabel, button, label, set_prop

FEATURES = [
    ("🧭", "Geführte Workflows", "Du beantwortest ein paar Fragen – PAGER baut daraus den perfekten Auftrag."),
    ("🤖", "Der KI-Agent arbeitet", "Er liest deine Unterlagen und liefert Text oder fertige Dateien."),
    ("💡", "Wird mit jedem Lauf besser", "Verlauf, Chat und Lessons Learned merken sich, was wichtig ist."),
]
HOW = [
    ("1", "Workflow wählen", "Auf der Startseite die passende Kachel öffnen."),
    ("2", "Fragen beantworten", "Schritt für Schritt, Dateien per Drag & Drop."),
    ("3", "Prüfen & starten", "Alles auf einen Blick – dann geht der Auftrag an die KI."),
    ("4", "Ergebnis nutzen", "Text oder Dateien speichern, alles bleibt im Verlauf."),
]
CONNECT = {
    "keep": ("✅", "So lassen", ""),
    "agent": ("🔌", "KI-Agent verbinden", "Claude Code oder GitHub Copilot CLI einrichten und testen."),
    "demo": ("🧪", "Erst mal ausprobieren", "Demo-Modus: simulierte Antworten, ohne KI."),
}


def _icon_label(size: int, ratio: float) -> QLabel:
    icon = QLabel()
    icon.setAlignment(Qt.AlignCenter)
    pix = QPixmap(str(RESOURCES / "app-icon.png"))
    if not pix.isNull():
        pix = pix.scaledToWidth(int(size * ratio), Qt.SmoothTransformation)
        pix.setDevicePixelRatio(ratio)
        icon.setPixmap(pix)
    return icon


def _centered(text: str, name: str) -> QLabel:
    lbl = label(text, name, wrap=True)
    lbl.setAlignment(Qt.AlignCenter)
    return lbl


class OptionTile(QFrame):
    """Auswahlkachel (Stil wie im Einrichtungsassistenten)."""

    clicked = Signal(str)

    def __init__(self, key: str, icon: str, title: str, text: str):
        super().__init__()
        self.key = key
        self.setObjectName("ChoiceCard")
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(150)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 18, 16, 14)
        lay.setSpacing(6)
        lay.addWidget(_centered(icon, "ChoiceIcon"))
        self.title = _centered(title, "H3")
        lay.addWidget(self.title)
        self.text = _centered(text, "Faint")
        lay.addWidget(self.text)
        lay.addStretch()

    def set_selected(self, on: bool) -> None:
        set_prop(self, "selected", on)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit(self.key)
        super().mouseReleaseEvent(event)


class WorkflowTile(QFrame):
    """Zeile „erster Workflow“: Symbol, Name, Beschreibung."""

    clicked = Signal(str)

    def __init__(self, wf: Workflow):
        super().__init__()
        self.key = wf.id
        self.setObjectName("ChoiceCard")
        self.setCursor(Qt.PointingHandCursor)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(16, 12, 16, 12)
        lay.setSpacing(14)
        icon = label(wf.icon, "ChoiceIcon")
        icon.setFixedWidth(44)
        icon.setAlignment(Qt.AlignCenter)
        lay.addWidget(icon)
        texts = QVBoxLayout()
        texts.setSpacing(2)
        texts.addWidget(label(wf.name, "H3", wrap=True))
        desc = " ".join(wf.description.split())
        if desc:
            texts.addWidget(label(desc if len(desc) <= 160 else desc[:159] + "…", "Faint", wrap=True))
        lay.addLayout(texts, 1)

    def set_selected(self, on: bool) -> None:
        set_prop(self, "selected", on)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit(self.key)
        super().mouseReleaseEvent(event)


class IntroAssistant(QDialog):
    """Einführung: erklärt PAGER, richtet die Verbindung ein und startet den ersten Workflow.

    ``open_setup``: Funktion, die den Einrichtungsassistenten zeigt und ``True`` liefert, wenn die
    Verbindung eingerichtet wurde. Nach „Workflow starten“ steht der gewählte Workflow in
    :attr:`chosen`, die Verbindung in :attr:`connection` (``keep`` | ``agent`` | ``demo``).
    """

    def __init__(self, settings: Settings, workflows: list[Workflow], open_setup, parent: QWidget | None = None):
        super().__init__(parent)
        self.settings = settings
        self.workflows = workflows
        self.open_setup = open_setup
        self.setObjectName("Assistant")
        self.setWindowTitle("Einführung in PAGER")
        self.setModal(True)
        self.setMinimumSize(560, 520)
        self.resize(760, 640)
        self.setStyleSheet(f"#Assistant {{ background: {C['surface']}; }}")
        # Bestehende Verbindung anbieten, wenn schon etwas eingerichtet ist (nicht beim Auslieferungszustand)
        self.connection = "keep" if settings.setup_done or settings.backend != "chat" else ""
        self.chosen: Workflow | None = next(iter(workflows), None)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        self.stack = AnimatedStack()
        root.addWidget(self.stack, 1)
        self.pages = ["welcome", "how", "connect", "workflow", "ready"]
        for build in (self._build_welcome, self._build_how, self._build_connect, self._build_workflow,
                      self._build_ready):
            self.stack.addWidget(build())

        foot = QFrame()
        foot.setObjectName("AssistantFoot")
        fl = QHBoxLayout(foot)
        fl.setContentsMargins(28, 16, 28, 16)
        self.dots = PageDots()
        self.dots.set_count(len(self.pages))
        fl.addWidget(self.dots, 0, Qt.AlignVCenter)
        fl.addStretch()
        self.skip_btn = button("Später", "ghost")
        self.skip_btn.clicked.connect(self.reject)
        fl.addWidget(self.skip_btn)
        self.back_btn = button("Zurück", "ghost")
        self.back_btn.clicked.connect(self._back)
        fl.addWidget(self.back_btn)
        self.next_btn = button("Weiter", "large")
        self.next_btn.setMinimumWidth(170)
        self.next_btn.setDefault(True)
        self.next_btn.clicked.connect(self._next)
        fl.addWidget(self.next_btn)
        root.addWidget(foot)
        self._update_nav()

    # ---- Seiten --------------------------------------------------------------------
    @staticmethod
    def _scroll_page(margins=(56, 44, 56, 16)) -> tuple[QWidget, QVBoxLayout]:
        """Seite in einer Scrollfläche – bleibt auch in kleinen Fenstern vollständig erreichbar."""
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setStyleSheet("QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; }")
        body = QWidget()
        lay = QVBoxLayout(body)
        lay.setContentsMargins(*margins)
        lay.setSpacing(10)
        scroll.setWidget(body)
        return scroll, lay

    def _build_welcome(self) -> QWidget:
        page, lay = self._scroll_page((64, 40, 64, 16))
        lay.addStretch(1)
        lay.addWidget(_icon_label(96, self.devicePixelRatioF()))
        lay.addSpacing(6)
        lay.addWidget(_centered("Willkommen bei PAGER", "Hero"))
        lay.addWidget(_centered("Lass uns PAGER gemeinsam einrichten und deinen ersten Workflow durchspielen.",
                                "Muted"))
        lay.addSpacing(22)
        for icon, title, text in FEATURES:
            row = QHBoxLayout()
            row.setSpacing(16)
            ic = label(icon, "ChoiceIcon")
            ic.setFixedWidth(48)
            ic.setAlignment(Qt.AlignTop | Qt.AlignHCenter)
            row.addWidget(ic)
            texts = QVBoxLayout()
            texts.setSpacing(1)
            texts.addWidget(label(title, "H3"))
            texts.addWidget(label(text, "Faint", wrap=True))
            row.addLayout(texts, 1)
            lay.addLayout(row)
            lay.addSpacing(8)
        lay.addStretch(2)
        return page

    def _build_how(self) -> QWidget:
        page, lay = self._scroll_page()
        lay.addWidget(_centered("So läuft ein Workflow", "Hero"))
        lay.addWidget(_centered("Vier Schritte – PAGER führt dich durch jeden davon.", "Muted"))
        lay.addSpacing(22)
        for number, title, text in HOW:
            row = QHBoxLayout()
            row.setSpacing(16)
            dot = label(number, "StepDot")
            dot.setFixedSize(30, 30)
            dot.setAlignment(Qt.AlignCenter)
            set_prop(dot, "state", "current")
            row.addWidget(dot, 0, Qt.AlignTop)
            texts = QVBoxLayout()
            texts.setSpacing(1)
            texts.addWidget(label(title, "H3"))
            texts.addWidget(label(text, "Faint", wrap=True))
            row.addLayout(texts, 1)
            lay.addLayout(row)
            lay.addSpacing(10)
        lay.addStretch()
        return page

    def _build_connect(self) -> QWidget:
        page, lay = self._scroll_page()
        lay.addWidget(_centered("Verbindung zur KI", "Hero"))
        lay.addWidget(_centered("Womit soll PAGER arbeiten?", "Muted"))
        lay.addSpacing(18)
        row = QHBoxLayout()
        row.setSpacing(14)
        self.tiles: dict[str, OptionTile] = {}
        for key, (icon, title, text) in CONNECT.items():
            if key == "keep":
                if not self.connection:
                    continue
                text = f"Aktuell: {self.settings.backend_label}"
            tile = OptionTile(key, icon, title, text)
            tile.clicked.connect(self._choose_connection)
            row.addWidget(tile)
            self.tiles[key] = tile
        lay.addLayout(row)
        self.connect_hint = _centered("", "Faint")
        lay.addSpacing(6)
        lay.addWidget(self.connect_hint)
        lay.addStretch()
        self._choose_connection(self.connection or "agent")
        return page

    def _build_workflow(self) -> QWidget:
        page, lay = self._scroll_page()
        lay.addWidget(_centered("Dein erster Workflow", "Hero"))
        lay.addWidget(_centered("Wähle einen Workflow zum Durchspielen.", "Muted"))
        lay.addSpacing(16)
        self.wf_tiles: dict[str, WorkflowTile] = {}
        for wf in self.workflows:
            tile = WorkflowTile(wf)
            tile.clicked.connect(self._choose_workflow)
            lay.addWidget(tile)
            self.wf_tiles[wf.id] = tile
        if not self.workflows:
            lay.addWidget(_centered("Noch keine Workflows vorhanden. Unter Einstellungen → Ablage lassen sich die "
                                    "Beispiel-Workflows einblenden.", "Muted"))
        lay.addStretch()
        if self.chosen:
            self._choose_workflow(self.chosen.id)
        return page

    def _build_ready(self) -> QWidget:
        page, lay = self._scroll_page((64, 40, 64, 16))
        lay.addStretch(1)
        lay.addWidget(_centered("🧭", "IntroBig"))
        lay.addWidget(_centered("Los geht’s", "Hero"))
        self.ready_text = _centered("", "Muted")
        lay.addWidget(self.ready_text)
        lay.addSpacing(10)
        lay.addWidget(_centered("Oben auf jeder Seite erklärt dir ein Hinweis, was als Nächstes zu tun ist. "
                                "Du kannst die Einführung dort jederzeit beenden.", "Faint"))
        lay.addStretch(2)
        return page

    # ---- Auswahl ---------------------------------------------------------------------
    def _choose_connection(self, key: str) -> None:
        self.connection = key
        for k, tile in self.tiles.items():
            tile.set_selected(k == key)
        self.connect_hint.setText({
            "keep": "Die bestehende Verbindung wird verwendet.",
            "agent": "Im nächsten Schritt öffnet sich der Einrichtungsassistent (Verbindungstest inklusive).",
            "demo": "Ideal zum Kennenlernen – umstellen kannst du jederzeit in den Einstellungen.",
        }[key])
        if hasattr(self, "next_btn"):
            self._update_nav()

    def _choose_workflow(self, wf_id: str) -> None:
        self.chosen = next((w for w in self.workflows if w.id == wf_id), self.chosen)
        for k, tile in self.wf_tiles.items():
            tile.set_selected(k == wf_id)

    # ---- Navigation --------------------------------------------------------------------
    def _key(self) -> str:
        return self.pages[self.stack.currentIndex()]

    def _go(self, index: int) -> None:
        self.stack.slide_to(index, 1 if index > self.stack.currentIndex() else -1)
        self.dots.set_index(index)
        if self._key() == "ready":
            name = self.chosen.name if self.chosen else "–"
            mode = {"demo": "im Demo-Modus"}.get(self.connection, f"mit {self.settings.backend_label}")
            self.ready_text.setText(f"Wir starten „{name}“ {mode}.")
        self._update_nav()

    def _next(self) -> None:
        key = self._key()
        if key == "connect" and self.connection == "agent":
            if not self.open_setup():  # Einrichtungsassistent abgebrochen → hier bleiben
                self.connect_hint.setText("Die Einrichtung wurde nicht abgeschlossen. Erneut versuchen oder "
                                          "„Erst mal ausprobieren“ wählen.")
                return
            self.connection = "keep"
        if key == "connect" and self.connection == "demo":
            self.settings.backend = "demo"
        if key == "ready":
            self.accept()
            return
        self._go(self.stack.currentIndex() + 1)

    def _back(self) -> None:
        if self.stack.currentIndex() > 0:
            self._go(self.stack.currentIndex() - 1)

    def _update_nav(self) -> None:
        key = self._key()
        self.back_btn.setVisible(self.stack.currentIndex() > 0)
        self.next_btn.setEnabled(True)
        self.next_btn.setText({"welcome": "Los geht’s", "connect": "Weiter", "ready": "Workflow starten"}
                              .get(key, "Weiter"))
        if key == "connect" and self.connection == "agent":
            self.next_btn.setText("Einrichten …")
        if key in ("workflow", "ready") and self.chosen is None:
            self.next_btn.setEnabled(False)


# ---------------------------------------------------------------------------
# Begleiter für den ersten Durchlauf

STAGES: dict[str, tuple[int, str, str]] = {
    # Stufe → (Schritt, Titel, Text)
    "home": (1, "Workflow wählen", "Klicke auf einer Kachel auf „Starten“."),
    "questions": (2, "Fragen beantworten", "Pflichtfelder sind mit * markiert, „?“ erklärt ein Feld. "
                                            "Mit „Weiter“ geht es zum nächsten Schritt."),
    "agent": (2, "Mit dem Agenten sprechen", "In diesem Agent-Fenster schreibst du direkt mit dem KI-Agenten. "
                                             "„Weiter“ geht, sobald er geantwortet hat."),
    "review": (3, "Prüfen & starten", "Hier siehst du alle Angaben, „Bearbeiten“ springt zurück. "
                                      "Mit dem blauen Knopf unten rechts geht der Auftrag los."),
    "running": (4, "Der Agent arbeitet", "Den Fortschritt siehst du live – das kann ein paar Minuten dauern. "
                                         "„Abbrechen“ stoppt den Lauf."),
    "handoff": (4, "Prompt übergeben", "Der Prompt ist in der Zwischenablage. Füge ihn in Copilot Chat ein und "
                                       "kopiere die Antwort zurück nach PAGER."),
    "done": (4, "Geschafft! 🎉", "Speichere das Ergebnis oder öffne den Arbeitsordner. Alle Läufe findest du unter "
                                "„Verlauf“, eigene Workflows legst du unter Einstellungen → Workflows an."),
    "failed": (4, "Das hat nicht geklappt", "Die Meldung erklärt den Grund. Prüfe die Verbindung unter "
                                           "Einstellungen → „Nur Verbindung einrichten“ und starte erneut."),
}
TOTAL_STEPS = 4


class CoachBanner(QFrame):
    """Hinweis der Einführung oben auf einer Seite: Schritt, Titel, Text und „Beenden“."""

    end_requested = Signal()
    finish_requested = Signal()

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("Coach")
        self.stage = ""
        lay = QHBoxLayout(self)
        lay.setContentsMargins(16, 12, 12, 12)
        lay.setSpacing(14)
        icon = label("🧭", "CoachIcon")
        icon.setAlignment(Qt.AlignTop)
        lay.addWidget(icon, 0, Qt.AlignTop)
        texts = QVBoxLayout()
        texts.setSpacing(2)
        self.step = label("", "CoachStep")
        self.title = label("", "CoachTitle", wrap=True)
        self.text = FlexLabel("", "CoachText")
        for w in (self.step, self.title, self.text):
            texts.addWidget(w)
        lay.addLayout(texts, 1)
        self.finish_btn = button("Einführung abschließen", "primary")
        self.finish_btn.clicked.connect(self.finish_requested)
        lay.addWidget(self.finish_btn, 0, Qt.AlignVCenter)
        self.end_btn = button("Beenden", "ghost", "Einführung beenden (in den Einstellungen wiederholbar)")
        self.end_btn.clicked.connect(self.end_requested)
        lay.addWidget(self.end_btn, 0, Qt.AlignTop)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Maximum)
        self.hide()

    def show_stage(self, stage: str, launch_text: str = "") -> None:
        number, title, text = STAGES[stage]
        if stage == "review" and launch_text:
            text = text.replace("Mit dem blauen Knopf unten rechts", f"Mit „{launch_text.strip()}“")
        appearing = self.isHidden() or stage != self.stage
        self.stage = stage
        self.step.setText(f"EINFÜHRUNG · SCHRITT {number} VON {TOTAL_STEPS}")
        self.title.setText(title)
        self.text.setText(text)
        done = stage == "done"
        self.finish_btn.setVisible(done)
        self.end_btn.setVisible(not done)
        set_prop(self, "kind", "done" if done else "failed" if stage == "failed" else "")
        self.show()
        if appearing:
            QTimer.singleShot(0, lambda: fade_in(self, 260))

    def clear(self) -> None:
        self.stage = ""
        self.hide()
