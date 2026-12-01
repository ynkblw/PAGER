"""Coverflow: Dateien als Vorschaukarten, die mittlere groß und frontal, die übrigen gedreht daneben.

Bedienung: Klick auf eine Karte holt sie in die Mitte, Klick (oder Doppelklick, Enter) auf die mittlere
öffnet sie. Mausrad, Wischen/Ziehen und die Pfeiltasten blättern.
"""

from __future__ import annotations

import math
import re
from pathlib import Path

from PySide6.QtCore import QEasingCurve, QPointF, QRectF, Qt, QVariantAnimation, Signal
from PySide6.QtGui import (
    QColor, QFont, QImage, QImageReader, QLinearGradient, QPainter, QPainterPath, QPen, QPolygonF, QTransform,
)
from PySide6.QtWidgets import QSizePolicy, QWidget

from pager.ui.theme import C

CARD_W, CARD_H = 200, 260  # Kartengröße (logische Pixel, bei Zoom 1)
IMAGE_BOX = 260  # Bilder: so groß wie möglich innerhalb dieses Quadrats
SCALE = 2  # Karten in doppelter Auflösung zeichnen (scharf auf HiDPI)

TYPES = {  # Endung → (Symbol, Farbe, Bezeichnung)
    ".pdf": ("📕", "#D14343", "PDF"), ".docx": ("📘", "#2B5CD6", "Word"), ".doc": ("📘", "#2B5CD6", "Word"),
    ".xlsx": ("📗", "#1F9D6B", "Excel"), ".xls": ("📗", "#1F9D6B", "Excel"), ".csv": ("📗", "#1F9D6B", "CSV"),
    ".pptx": ("📙", "#E8590C", "PowerPoint"), ".md": ("📝", "#475569", "Markdown"),
    ".txt": ("📝", "#475569", "Text"), ".html": ("🌐", "#0E9AA7", "HTML"), ".json": ("🧾", "#8A5CF6", "JSON"),
    ".xml": ("🧾", "#8A5CF6", "XML"), ".yaml": ("🧾", "#8A5CF6", "YAML"), ".yml": ("🧾", "#8A5CF6", "YAML"),
    ".zip": ("🗜", "#B7791F", "ZIP"), ".scl": ("🧩", "#0E9AA7", "SCL"), ".py": ("🧩", "#475569", "Python"),
}
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp", ".svg"}
TEXT_PREVIEW_MAX_BYTES = 15 * 1024 * 1024

_cache: dict[tuple[str, float, int], tuple[QImage, QImage]] = {}


# ---------------------------------------------------------------------------
# Vorschaukarten


def _preview_text(path: Path) -> str:
    """Anfang des Inhalts für die Karte (erste Seite bei PDFs), leer wenn nicht lesbar."""
    try:
        if path.stat().st_size > TEXT_PREVIEW_MAX_BYTES:
            return ""
        if path.suffix.lower() == ".pdf":
            from pypdf import PdfReader
            reader = PdfReader(str(path))
            text = reader.pages[0].extract_text() if reader.pages else ""
        else:
            from pager.core.extract import extract_text
            text = extract_text(path) or ""
    except Exception:  # noqa: BLE001 – defekte Datei: Karte ohne Text
        return ""
    if path.suffix.lower() == ".md":
        text = re.sub(r"^[#>\-*\s]+|[*_`]+", "", text, flags=re.M)
    text = re.sub(r"^[\s|:\-]+$", "", text, flags=re.M).replace("|", "  ")  # Tabellen (Excel, CSV, Markdown)
    lines = [" ".join(line.split()) for line in text.splitlines()]
    return "\n".join(line for line in lines if line)[:1200]


def _image_card(path: Path) -> QImage | None:
    reader = QImageReader(str(path))
    reader.setAutoTransform(True)
    size = reader.size()
    if size.isValid() and size.width() > 0 and size.height() > 0:
        f = min(IMAGE_BOX * SCALE / size.width(), IMAGE_BOX * SCALE / size.height())
        reader.setScaledSize(size * f)
    img = reader.read()
    if img.isNull():
        return None
    w, h = img.width(), img.height()
    card = QImage(w, h, QImage.Format_ARGB32_Premultiplied)
    card.fill(Qt.transparent)
    p = QPainter(card)
    p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
    clip = QPainterPath()
    clip.addRoundedRect(QRectF(0, 0, w, h), 6 * SCALE, 6 * SCALE)
    p.setClipPath(clip)
    p.fillRect(card.rect(), QColor("white"))
    p.drawImage(0, 0, img)
    p.end()
    card.setDevicePixelRatio(SCALE)
    return card


def _document_card(path: Path) -> QImage:
    icon, color, kind = TYPES.get(path.suffix.lower(), ("📄", "#8C94A5", path.suffix[1:].upper() or "Datei"))
    w, h = CARD_W, CARD_H
    card = QImage(w * SCALE, h * SCALE, QImage.Format_ARGB32_Premultiplied)
    card.setDevicePixelRatio(SCALE)
    card.fill(Qt.transparent)
    p = QPainter(card)
    p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
    paper = QPainterPath()
    paper.addRoundedRect(QRectF(0.5, 0.5, w - 1, h - 1), 7, 7)
    p.fillPath(paper, QColor("white"))
    p.setClipPath(paper)

    # Kopf in der Farbe des Dateityps
    head = QRectF(0, 0, w, 58)
    accent = QColor(color)
    p.fillRect(head, accent)
    f = QFont()
    f.setPointSizeF(22)
    p.setFont(f)
    p.setPen(QColor("white"))
    p.drawText(QRectF(14, 0, 40, 58), Qt.AlignVCenter | Qt.AlignLeft, icon)
    f.setPointSizeF(11)
    f.setBold(True)
    p.setFont(f)
    p.drawText(QRectF(54, 0, w - 66, 58), Qt.AlignVCenter | Qt.AlignLeft, kind)

    text = _preview_text(path)
    body = QRectF(14, 70, w - 28, h - 84)
    if text:
        f = QFont()
        f.setPointSizeF(6.6)
        p.setFont(f)
        p.setPen(QColor(C["muted"]))
        p.drawText(body, Qt.TextWordWrap | Qt.AlignTop | Qt.AlignLeft, text)
        fade = QLinearGradient(0, h - 70, 0, h)
        fade.setColorAt(0, QColor(255, 255, 255, 0))
        fade.setColorAt(1, QColor(255, 255, 255, 255))
        p.fillRect(QRectF(0, h - 70, w, 70), fade)
    else:  # angedeutete Textzeilen
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(C["border"]))
        y = body.top() + 4
        for i in range(9):
            width = body.width() * (0.55 if i % 4 == 3 else 0.92 - 0.06 * (i % 3))
            p.drawRoundedRect(QRectF(body.left(), y, width, 6), 3, 3)
            y += 16
    p.setClipping(False)
    p.setPen(QPen(QColor(C["border_strong"]), 1))
    p.setBrush(Qt.NoBrush)
    p.drawPath(paper)
    p.end()
    return card


def _reflection(card: QImage) -> QImage:
    """Gespiegelte Karte, nach unten ausblendend."""
    ref = card.mirrored(False, True).convertToFormat(QImage.Format_ARGB32_Premultiplied)
    ref.setDevicePixelRatio(card.devicePixelRatio())
    p = QPainter(ref)
    p.setCompositionMode(QPainter.CompositionMode_DestinationIn)
    h = ref.height() / ref.devicePixelRatio()
    grad = QLinearGradient(0, 0, 0, h * 0.45)
    grad.setColorAt(0, QColor(0, 0, 0, 55))
    grad.setColorAt(1, QColor(0, 0, 0, 0))
    p.fillRect(QRectF(0, 0, ref.width(), h), grad)
    p.end()
    return ref


def cover_for(path: Path) -> tuple[QImage, QImage]:
    """Karte und Spiegelung einer Datei (zwischengespeichert, solange sich die Datei nicht ändert)."""
    try:
        st = path.stat()
        key = (str(path), st.st_mtime, st.st_size)
    except OSError:
        key = (str(path), 0.0, 0)
    if key not in _cache:
        card = _image_card(path) if path.suffix.lower() in IMAGE_SUFFIXES else None
        card = card or _document_card(path)
        _cache[key] = (card, _reflection(card))
        if len(_cache) > 200:
            _cache.pop(next(iter(_cache)))
    return _cache[key]


# ---------------------------------------------------------------------------
# Ansicht


class CoverFlow(QWidget):
    current_changed = Signal(int)
    activated = Signal(int)  # mittlere Karte geöffnet

    ANGLE = 58  # Drehung der seitlichen Karten (Grad)

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setMouseTracking(True)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMinimumHeight(220)
        self.paths: list[Path] = []
        self._covers: list[tuple[QImage, QImage]] = []
        self._pos = 0.0  # angezeigte Position (gleitet zum Ziel)
        self._target = 0
        self._polys: list[tuple[int, QPolygonF]] = []  # Trefferflächen, vorderste zuerst
        self._wheel = 0
        self._drag: tuple[float, float] | None = None  # (Start-x, Start-Position)
        self._dragged = False
        self._anim = QVariantAnimation(self, duration=420, easingCurve=QEasingCurve.OutCubic)
        self._anim.valueChanged.connect(self._set_pos)

    # ---- Daten -----------------------------------------------------------
    def set_files(self, paths: list[Path]) -> None:
        current = self.current_path()
        self.paths = list(paths)
        self._covers = [cover_for(p) for p in self.paths]
        index = self.paths.index(current) if current in self.paths else 0
        self._anim.stop()
        self._target = index
        self._pos = float(index)
        self.update()
        self.current_changed.emit(index)

    def current(self) -> int:
        return self._target

    def current_path(self) -> Path | None:
        return self.paths[self._target] if 0 <= self._target < len(self.paths) else None

    def go(self, index: int) -> None:
        if not self.paths:
            return
        index = max(0, min(index, len(self.paths) - 1))
        if index != self._target:
            self._target = index
            self.current_changed.emit(index)
        self._anim.stop()
        self._anim.setStartValue(self._pos)
        self._anim.setEndValue(float(index))
        self._anim.start()

    def _set_pos(self, value):
        self._pos = float(value)
        self.update()

    # ---- Zeichnen --------------------------------------------------------
    def _zoom(self) -> float:
        tallest = max((c.height() / c.devicePixelRatio() for c, _ in self._covers), default=CARD_H)
        return max(0.4, min(1.15, (self.height() * 0.66) / tallest))

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        if not self._covers:
            return
        zoom = self._zoom()
        tallest = max(c.height() / c.devicePixelRatio() for c, _ in self._covers)
        baseline = (self.height() - tallest * zoom) / 2 + tallest * zoom - 0.12 * tallest * zoom
        cx = self.width() / 2
        side = CARD_W * zoom * 1.0  # Abstand der ersten Nachbarkarte
        step = CARD_W * zoom * 0.34  # Abstand weiterer Karten

        order = sorted(range(len(self._covers)), key=lambda i: -abs(i - self._pos))
        polys = []
        for i in order:
            d = i - self._pos
            ad = abs(d)
            if ad > 7:
                continue
            x = d * side if ad <= 1 else math.copysign(side + (ad - 1) * step, d)
            t = max(-1.0, min(1.0, d))
            scale = zoom * (1 - 0.14 * min(ad, 1))
            card, ref = self._covers[i]
            w, h = card.width() / card.devicePixelRatio(), card.height() / card.devicePixelRatio()
            tr = QTransform()
            tr.translate(cx + x, baseline)
            tr.rotate(t * self.ANGLE, Qt.YAxis)  # innere Kante weicht zurück
            tr.scale(scale, scale)
            p.setTransform(tr)
            rect = QRectF(-w / 2, -h, w, h)
            p.drawImage(QRectF(-w / 2, 2, w, h), ref)
            p.drawImage(rect, card)
            if ad > 0.01:  # seitliche Karten etwas zurücknehmen
                shade = QColor(C["bg"])
                shade.setAlphaF(min(0.55, 0.32 * ad))
                p.fillRect(rect, shade)
            polys.append((i, tr.map(QPolygonF(rect))))
        p.resetTransform()
        self._polys = list(reversed(polys))
        p.end()

    def _hit(self, pos: QPointF) -> int | None:
        for i, poly in self._polys:
            if poly.containsPoint(pos, Qt.OddEvenFill):
                return i
        return None

    # ---- Bedienung -------------------------------------------------------
    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._drag = (event.position().x(), self._pos)
            self._dragged = False
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._drag and event.buttons() & Qt.LeftButton:
            dx = event.position().x() - self._drag[0]
            if abs(dx) > 6 or self._dragged:
                self._dragged = True
                self._anim.stop()
                spacing = CARD_W * self._zoom() * 0.6
                self._pos = max(0.0, min(len(self.paths) - 1.0, self._drag[1] - dx / spacing))
                self.update()
        else:
            self.setCursor(Qt.PointingHandCursor if self._hit(event.position()) is not None else Qt.ArrowCursor)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self._drag:
            self._drag = None
            if self._dragged:
                self.go(round(self._pos))
            else:
                hit = self._hit(event.position())
                if hit is not None:
                    if hit == self._target and abs(self._pos - hit) < 0.05:
                        self.activated.emit(hit)
                    else:
                        self.go(hit)
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event):
        hit = self._hit(event.position())
        if hit is not None and hit == self._target:
            self.activated.emit(hit)

    def wheelEvent(self, event):
        delta = event.angleDelta()
        self._wheel += delta.x() if abs(delta.x()) > abs(delta.y()) else -delta.y()
        if abs(self._wheel) >= 120:
            self.go(self._target + (1 if self._wheel > 0 else -1))
            self._wheel = 0
        event.accept()

    def keyPressEvent(self, event):
        key = event.key()
        if key in (Qt.Key_Left, Qt.Key_Up):
            self.go(self._target - 1)
        elif key in (Qt.Key_Right, Qt.Key_Down):
            self.go(self._target + 1)
        elif key == Qt.Key_Home:
            self.go(0)
        elif key == Qt.Key_End:
            self.go(len(self.paths) - 1)
        elif key in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space) and self.paths:
            self.activated.emit(self._target)
        else:
            super().keyPressEvent(event)
