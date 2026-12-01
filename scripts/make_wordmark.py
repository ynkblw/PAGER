"""Erzeugt ``resources/pager-wordmark.png``: das Wort „PAGER“ im Stil des ATLAS-AI-Schriftzugs.

Die Schrift des Logos liegt nicht vor; am nächsten kommt Arial Black, schräg gestellt wie das Logo.
Das Ergebnis wird als Bild mitgeliefert, damit es auf allen Systemen gleich aussieht.

    uv run python scripts/make_wordmark.py
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QGuiApplication, QImage, QPainter, QPainterPath, QTransform

OUT = Path(__file__).resolve().parent.parent / "src" / "pager" / "resources" / "pager-wordmark.png"
COLOR = "#1D1D1B"  # Dunkelgrau des Logos („AS AI“)
SKEW = 0.21  # Neigung des Logos
CAP_HEIGHT = 160  # px (Ausgabe in hoher Auflösung, die Oberfläche verkleinert)


def main() -> None:
    _app = QGuiApplication.instance() or QGuiApplication([])
    if not QFontDatabase.styles("Arial Black"):
        raise SystemExit("Schrift „Arial Black“ nicht installiert.")
    font = QFontDatabase.font("Arial Black", "Regular", 100)
    font.setPixelSize(round(CAP_HEIGHT / 0.716))  # Versalhöhe von Arial Black ≈ 0,716 em
    font.setLetterSpacing(QFont.PercentageSpacing, 104)
    path = QPainterPath()
    path.addText(QPointF(0, 0), font, "PAGER")
    path = QTransform(1, 0, -SKEW, 1, 0, 0).map(path)
    box = path.boundingRect().adjusted(-4, -4, 4, 4)
    image = QImage(int(box.width()) + 1, int(box.height()) + 1, QImage.Format_ARGB32_Premultiplied)
    image.fill(Qt.transparent)
    p = QPainter(image)
    p.setRenderHint(QPainter.Antialiasing)
    p.translate(-box.left(), -box.top())
    p.fillPath(path, QColor(COLOR))
    p.end()
    image.save(str(OUT))
    print(f"{OUT} ({image.width()} × {image.height()})")


if __name__ == "__main__":
    main()
