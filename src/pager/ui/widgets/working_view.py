"""Ladeansicht bei Rückgabe „nur Dateien“: das drehende ATLAS-AI-Logo, solange der Agent arbeitet.

Zwischenstände des Agenten (temporäre Dateien) bleiben so verborgen; die fertigen Dateien zeigt die
Ergebnisliste erst, wenn der Lauf beendet ist.
"""

from __future__ import annotations

import math

from PySide6.QtCore import QElapsedTimer, QRect, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QMovie, QPainter
from PySide6.QtWidgets import QSizePolicy, QVBoxLayout, QWidget

from pager.ui import devmode
from pager.ui.theme import RESOURCES
from pager.ui.widgets.common import button, label

BRAND_RED = "#D70A12"  # Rot aus dem ATLAS-AI-Schriftzug


class _LogoAnimation(QWidget):
    """Der sich drehende ATLAS-AI-Schriftzug (GIF) und darunter drei nacheinander aufleuchtende Punkte."""

    GIF = RESOURCES / "atlas-ai-spin.gif"
    CROP = QRect(248, 360, 304, 80)  # Bereich des Schriftzugs im 800×800-GIF (Rest ist transparent)
    WIDTH = 340  # Anzeigebreite des Schriftzugs

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._movie = QMovie(str(self.GIF), parent=self)
        self._movie.setCacheMode(QMovie.CacheAll)
        self._movie.frameChanged.connect(self.update)
        self._clock = QElapsedTimer()
        self._logo_h = round(self.WIDTH * self.CROP.height() / self.CROP.width())
        h = self._logo_h + 56
        self.setMinimumWidth(self.WIDTH + 40)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setFixedHeight(h)

    def start(self):
        self._clock.restart()
        self._movie.start()

    def stop(self):
        self._movie.stop()

    def paintEvent(self, _event):
        t = self._clock.elapsed() / 1000 if self._clock.isValid() else 0.0
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        cx = self.width() / 2
        frame = self._movie.currentImage()
        if not frame.isNull():
            src = self.CROP if frame.rect().contains(self.CROP) else frame.rect()
            p.drawImage(QRectF(cx - self.WIDTH / 2, 0, self.WIDTH, self._logo_h), frame, QRectF(src))

        dots_y = self._logo_h + 32
        p.setPen(Qt.NoPen)
        for i in range(3):
            phase = (math.sin(t * 4.0 - i * 0.9) + 1) / 2  # 0 … 1
            color = QColor(BRAND_RED)
            color.setAlphaF(0.25 + 0.75 * phase)
            p.setBrush(color)
            r = 4 + 1.6 * phase
            p.drawEllipse(QRectF(cx + (i - 1) * 22 - r, dots_y - r, 2 * r, 2 * r))
        p.end()


class WorkingView(QWidget):
    """Platzhalter für die Ergebnis-Dateien, solange der Agent arbeitet.

    Im Entwicklermodus öffnet „CLI“ die rohe Ausgabe der arbeitenden Agenten (je Agent ein Fenster).
    """

    cli_requested = Signal()

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 24, 24, 24)
        lay.setSpacing(6)
        lay.addStretch(1)
        self.anim = _LogoAnimation()
        lay.addWidget(self.anim)
        lay.addSpacing(6)
        self.headline = label("Der Agent arbeitet an deinen Dateien …", "H2")
        self.headline.setAlignment(Qt.AlignCenter)
        lay.addWidget(self.headline)
        lay.addSpacing(10)
        self.cli_btn = button(">_ CLI", tooltip="Entwicklermodus: rohe Ausgabe der arbeitenden Agenten "
                                                  "(je Agent ein eigenes Fenster)")
        self.cli_btn.setObjectName("CliButton")
        devmode.mark(self.cli_btn)
        self.cli_btn.clicked.connect(self.cli_requested)
        lay.addWidget(self.cli_btn, 0, Qt.AlignHCenter)
        lay.addStretch(1)
        devmode.bind(self, self.cli_btn.setVisible)

    def start(self):
        self.anim.start()

    def stop(self):
        self.anim.stop()
