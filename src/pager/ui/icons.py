"""Symbole im Stil von Apples SF Symbols (Linien, runde Enden), gezeichnet statt Emojis.

Die Formen sind auf einem 24 × 24-Raster beschrieben und werden scharf für jede Bildschirmauflösung
gerendert.
"""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap


def _house(p: QPainter) -> None:
    roof = QPainterPath(QPointF(2.8, 11.2))
    roof.lineTo(12, 3.6)
    roof.lineTo(21.2, 11.2)
    p.drawPath(roof)
    body = QPainterPath(QPointF(5.4, 9.4))
    body.lineTo(5.4, 18.6)
    body.quadTo(5.4, 20.4, 7.2, 20.4)
    body.lineTo(16.8, 20.4)
    body.quadTo(18.6, 20.4, 18.6, 18.6)
    body.lineTo(18.6, 9.4)
    p.drawPath(body)
    door = QPainterPath(QPointF(9.9, 20.4))
    door.lineTo(9.9, 15.6)
    door.quadTo(9.9, 14.4, 11.1, 14.4)
    door.lineTo(12.9, 14.4)
    door.quadTo(14.1, 14.4, 14.1, 15.6)
    door.lineTo(14.1, 20.4)
    p.drawPath(door)


def _clock(p: QPainter) -> None:
    p.drawEllipse(QPointF(12, 12), 8.8, 8.8)
    hands = QPainterPath(QPointF(12, 6.8))
    hands.lineTo(12, 12)
    hands.lineTo(15.6, 14.4)
    p.drawPath(hands)


def _gear(p: QPainter) -> None:
    teeth, outer, inner = 8, 9.4, 7.3
    path = QPainterPath()
    step = 2 * math.pi / teeth
    for i in range(teeth):
        a = i * step - math.pi / 2
        pts = [(inner, a - step * 0.5), (inner, a - step * 0.24), (outer, a - step * 0.16),
               (outer, a + step * 0.16), (inner, a + step * 0.24)]
        for j, (r, ang) in enumerate(pts):
            pt = QPointF(12 + r * math.cos(ang), 12 + r * math.sin(ang))
            if i == 0 and j == 0:
                path.moveTo(pt)
            else:
                path.lineTo(pt)
    path.closeSubpath()
    p.drawPath(path)
    p.drawEllipse(QPointF(12, 12), 3.2, 3.2)


def _book(p: QPainter) -> None:
    """Aufgeschlagenes Buch (Lessons-Learned-Bibliothek)."""
    for side in (-1, 1):
        page = QPainterPath(QPointF(12, 6.4))
        page.cubicTo(12 + side * 2.2, 4.9, 12 + side * 5.6, 4.6, 12 + side * 8.8, 5.3)
        page.lineTo(12 + side * 8.8, 18.3)
        page.cubicTo(12 + side * 5.6, 17.6, 12 + side * 2.2, 17.9, 12, 19.4)
        p.drawPath(page)
    p.drawLine(QPointF(12, 6.4), QPointF(12, 19.4))


def _bubble(p: QPainter) -> None:
    """Sprechblase (Chat)."""
    path = QPainterPath(QPointF(7.4, 4.6))
    path.lineTo(16.6, 4.6)
    path.quadTo(20.6, 4.6, 20.6, 8.6)
    path.lineTo(20.6, 12.6)
    path.quadTo(20.6, 16.6, 16.6, 16.6)
    path.lineTo(11.4, 16.6)
    path.lineTo(7.2, 20.0)
    path.lineTo(7.4, 16.6)
    path.quadTo(3.4, 16.6, 3.4, 12.6)
    path.lineTo(3.4, 8.6)
    path.quadTo(3.4, 4.6, 7.4, 4.6)
    path.closeSubpath()
    p.drawPath(path)


SYMBOLS = {"house": _house, "clock": _clock, "gear": _gear, "book": _book, "bubble": _bubble}


def _render(name: str, color: QColor, size: int, ratio: float) -> QPixmap:
    pix = QPixmap(round(size * ratio), round(size * ratio))
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(size * ratio / 24, size * ratio / 24)
    p.setPen(QPen(color, 1.75, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setBrush(Qt.NoBrush)
    SYMBOLS[name](p)
    p.end()
    pix.setDevicePixelRatio(ratio)
    return pix


def symbol(name: str, color: str = "#0A6CFF", size: int = 18, disabled: str = "#AEAEB2") -> QIcon:
    """``QIcon`` eines Symbols (``house``, ``clock``, ``gear``, ``book``, ``bubble``) in 1×, 2× und 3× Auflösung."""
    icon = QIcon()
    for ratio in (1.0, 2.0, 3.0):
        icon.addPixmap(_render(name, QColor(color), size, ratio), QIcon.Normal)
        icon.addPixmap(_render(name, QColor(disabled), size, ratio), QIcon.Disabled)
    return icon


ICON_SIZE = QSize(18, 18)
