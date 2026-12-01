"""Dezente Animationen (an macOS/iOS angelehnt): Seitenwechsel, Einblenden, Schalter, Aktivitätsanzeige.

Alle Übergänge arbeiten mit Momentaufnahmen (``QWidget.grab``) in einer kurzzeitig darübergelegten
Ebene. Die echten Widgets bekommen so keine Grafikeffekte und bleiben voll bedienbar; nach
spätestens ~0,3 s ist die Ebene wieder weg.
"""

from __future__ import annotations

import math

from PySide6.QtCore import (
    Property, QCoreApplication, QEasingCurve, QElapsedTimer, QEvent, QObject, QPointF, QPropertyAnimation, QRectF, QSize, Qt,
    QTimer, QVariantAnimation, Signal,
)
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (
    QAbstractButton, QGraphicsDropShadowEffect, QGraphicsOpacityEffect, QStackedWidget, QWidget,
)

EASE = QEasingCurve.OutCubic
FAST, NORMAL, SLOW = 160, 260, 420


# ---------------------------------------------------------------------------
# Übergänge


class _SnapshotOverlay(QWidget):
    """Zeichnet alte und neue Ansicht übereinander, während der Übergang läuft."""

    def __init__(self, host: QWidget):
        super().__init__(host)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.old = QPixmap()
        self.new = QPixmap()
        self.t = 0.0
        self.dx = 0.0  # Verschiebung der neuen Ansicht zu Beginn (px)
        self.dy = 0.0
        self.hide()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        t = self.t
        if not self.old.isNull():
            p.setOpacity(1.0 - t)
            p.drawPixmap(QPointF(-self.dx * 0.35 * t, -self.dy * 0.35 * t), self.old)
        if not self.new.isNull():
            p.setOpacity(t)
            p.drawPixmap(QPointF(self.dx * (1 - t), self.dy * (1 - t)), self.new)
        p.end()


class Transition(QObject):
    """Überblendung eines Widgets, dessen Inhalt sich ändert.

    >>> tr = Transition(widget)
    >>> tr.capture()        # Momentaufnahme vor der Änderung, deckt das Widget ab
    >>> ...                 # Inhalt umbauen
    >>> tr.play(dx=24)      # neue Ansicht von rechts einblenden
    """

    def __init__(self, host: QWidget, duration: int = NORMAL):
        super().__init__(host)
        self.host = host
        self.overlay = _SnapshotOverlay(host)
        self.anim = QVariantAnimation(self, startValue=0.0, endValue=1.0, duration=duration, easingCurve=EASE)
        self.anim.valueChanged.connect(self._step)
        self.anim.finished.connect(self.overlay.hide)
        self._captured = False

    def capture(self) -> None:
        if not self.host.isVisible() or self.host.width() < 2:
            self._captured = False
            return
        self.anim.stop()
        self.overlay.hide()
        self.overlay.old = self.host.grab()
        self.overlay.new = QPixmap()
        self.overlay.t = 0.0
        self.overlay.setGeometry(self.host.rect())
        self.overlay.raise_()
        self.overlay.show()
        self._captured = True

    def play(self, dx: float = 0, dy: float = 10, defer: bool = True) -> None:
        if not self._captured:
            return
        self._captured = False
        if defer:  # erst nach dem Layout der neuen Ansicht aufnehmen
            QTimer.singleShot(0, lambda: self._start(dx, dy))
        else:
            self._start(dx, dy)

    def _start(self, dx: float, dy: float) -> None:
        try:
            self.overlay.hide()
            self.overlay.new = self.host.grab()
        except RuntimeError:  # Widget inzwischen gelöscht
            return
        self.overlay.dx, self.overlay.dy = dx, dy
        self.overlay.setGeometry(self.host.rect())
        self.overlay.raise_()
        self.overlay.show()
        self.anim.start()

    def _step(self, value) -> None:
        self.overlay.t = float(value)
        self.overlay.update()


class AnimatedStack(QStackedWidget):
    """``QStackedWidget`` mit sanftem Überblenden beim Seitenwechsel."""

    def __init__(self, parent: QWidget | None = None, dy: float = 12, dx: float = 0):
        super().__init__(parent)
        self._transition = Transition(self)
        self._dx, self._dy = dx, dy
        self.animated = True

    def setCurrentWidget(self, widget: QWidget) -> None:  # noqa: N802 (Qt-Name)
        self._switch(lambda: super(AnimatedStack, self).setCurrentWidget(widget), self.indexOf(widget))

    def setCurrentIndex(self, index: int) -> None:  # noqa: N802
        self._switch(lambda: super(AnimatedStack, self).setCurrentIndex(index), index)

    def _zoom_parts(self):
        if not hasattr(self, "_zoom"):
            self._zoom = _ZoomOverlay(self)
            self._zoom_anim = QVariantAnimation(self, easingCurve=QEasingCurve.OutQuart)
            self._zoom_anim.valueChanged.connect(self._zoom_step)
            self._zoom_anim.finished.connect(self._zoom.hide)
        self._zoom_anim.stop()
        self._transition.anim.stop()
        self._transition.overlay.hide()
        return self._zoom, self._zoom_anim

    def zoom_from(self, widget: QWidget, tile: QWidget, duration: int = 440) -> None:
        """Wechsel zu ``widget``: ``tile`` (z. B. eine Kachel der bisherigen Seite) wächst auf volle Größe."""
        if not self.animated or not self.isVisible() or not tile.isVisible():
            self.setCurrentWidget(widget)
            return
        z, anim = self._zoom_parts()
        z.hide()
        z.bg = self.grab()
        z.tile = tile.grab()
        z.page = QPixmap()
        z.start = QRectF(tile.mapTo(self, tile.rect().topLeft()), tile.size())
        z.t = 0.0
        z.setGeometry(self.rect())
        z.raise_()
        z.show()  # deckt den Wechsel ab, bis die neue Seite aufgenommen ist
        super().setCurrentWidget(widget)
        z.raise_()  # der Seitenwechsel hebt die neue Seite nach oben

        def go():
            try:
                z.hide()
                z.page = self.grab()
            except RuntimeError:
                return
            z.raise_()
            z.show()
            anim.setDuration(duration)
            anim.setStartValue(0.0)
            anim.setEndValue(1.0)
            anim.start()

        QTimer.singleShot(0, go)

    def zoom_back(self, widget: QWidget, find_tile, duration: int = 420) -> None:
        """Umkehrung von :meth:`zoom_from`: die aktuelle Seite schrumpft in eine Kachel von ``widget``.

        ``find_tile()`` liefert die Kachel erst nach dem Wechsel (die Startseite baut ihre Kacheln dabei
        neu auf). Ohne Kachel schrumpft die Seite zur Mitte und blendet aus.
        """
        if not self.animated or not self.isVisible() or widget is self.currentWidget():
            self.setCurrentWidget(widget)
            return
        z, anim = self._zoom_parts()
        z.hide()
        z.page = self.grab()
        z.bg = QPixmap()
        z.tile = QPixmap()
        z.start = QRectF(self.rect())
        z.t = 1.0
        z.setGeometry(self.rect())
        z.raise_()
        z.show()  # zeigt die bisherige Seite, bis die Startseite fertig aufgebaut ist
        super().setCurrentWidget(widget)
        z.raise_()

        def go():
            try:
                QCoreApplication.sendPostedEvents()  # neu aufgebaute Kacheln anzeigen und anordnen
                tile = find_tile()
                z.hide()
                z.bg = self.grab()
                visible = tile is not None and tile.isVisible() and \
                    QRectF(self.rect()).intersects(QRectF(tile.mapTo(self, tile.rect().topLeft()), tile.size()))
                if visible:
                    z.tile = tile.grab()
                    z.start = QRectF(tile.mapTo(self, tile.rect().topLeft()), tile.size())
                else:
                    full = QRectF(self.rect())
                    z.start = full.adjusted(full.width() * 0.3, full.height() * 0.3,
                                            -full.width() * 0.3, -full.height() * 0.3)
            except RuntimeError:
                return
            z.raise_()
            z.show()
            anim.setDuration(duration)
            anim.setStartValue(1.0)
            anim.setEndValue(0.0)
            anim.start()

        QTimer.singleShot(0, go)

    def _zoom_step(self, value) -> None:
        self._zoom.t = float(value)
        self._zoom.update()

    def slide_to(self, index: int, direction: int) -> None:
        """Wechsel mit seitlicher Bewegung (1 = vorwärts, -1 = zurück)."""
        dx, dy = self._dx, self._dy
        self._dx, self._dy = 36 * direction, 0
        try:
            self.setCurrentIndex(index)
        finally:
            self._dx, self._dy = dx, dy

    def _switch(self, apply, index: int) -> None:
        if not self.animated or index == self.currentIndex() or index < 0:
            apply()
            return
        self._transition.capture()
        apply()
        self._transition.overlay.raise_()  # der Seitenwechsel hebt die neue Seite nach oben
        self._transition.play(self._dx, self._dy)


class _ZoomOverlay(QWidget):
    """Eine Kachel wächst auf die volle Größe und wird dabei zur Seite (wie beim Öffnen einer App).

    ``t`` = 0: Kachel an ihrem Platz · ``t`` = 1: Seite füllt alles. Rückwärts abgespielt schrumpft die
    Seite wieder in ihre Kachel.
    """

    RADIUS = 16

    def __init__(self, host: QWidget):
        super().__init__(host)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.bg = QPixmap()  # Seite mit den Kacheln (Hintergrund)
        self.tile = QPixmap()  # Kachel
        self.page = QPixmap()  # Seite, die aus der Kachel wird
        self.start = QRectF()
        self.t = 0.0
        self.hide()

    def paintEvent(self, _event):
        t = self.t
        full = QRectF(self.rect())
        r = QRectF(
            self.start.x() + (full.x() - self.start.x()) * t,
            self.start.y() + (full.y() - self.start.y()) * t,
            self.start.width() + (full.width() - self.start.width()) * t,
            self.start.height() + (full.height() - self.start.height()) * t,
        )
        radius = self.RADIUS * (1 - t)
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        if not self.bg.isNull():  # Hintergrund tritt leicht zurück
            p.drawPixmap(0, 0, self.bg)
            p.fillRect(self.rect(), QColor(245, 245, 247, round(150 * t)))
        p.setPen(Qt.NoPen)
        for spread, alpha in ((14, 10), (8, 14), (3, 18)):  # weicher Schatten unter der Kachel
            p.setBrush(QColor(16, 24, 40, round(alpha * (1 - t * 0.7))))
            p.drawRoundedRect(r.adjusted(-spread / 2, -spread / 4, spread / 2, spread), radius + spread / 2,
                              radius + spread / 2)
        clip = QPainterPath()
        clip.addRoundedRect(r, radius, radius)
        p.setClipPath(clip)
        p.fillRect(r, QColor(245, 245, 247))
        if not self.page.isNull():  # Seite füllt die Kachel (seitenverhältnistreu, mittig)
            dpr = self.page.devicePixelRatio()
            nw, nh = self.page.width() / dpr, self.page.height() / dpr  # logische Größe
            scale = max(r.width() / nw, r.height() / nh)
            w, h = nw * scale, nh * scale
            p.setOpacity(min(1.0, t * 1.6))
            p.drawPixmap(QRectF(r.center().x() - w / 2, r.center().y() - h / 2, w, h), self.page,
                         QRectF(self.page.rect()))
        if not self.tile.isNull():  # Kachel blendet zu Beginn aus
            p.setOpacity(max(0.0, 1.0 - t * 2.2))
            p.drawPixmap(r, self.tile, QRectF(self.tile.rect()))
        p.end()


def fade_in(widget: QWidget, duration: int = NORMAL, delay: int = 0) -> None:
    """Blendet ein Widget weich ein. Der Effekt wird danach wieder entfernt."""
    if widget.graphicsEffect() is not None:
        return  # vorhandene Effekte (z. B. Schatten) nicht ersetzen
    effect = QGraphicsOpacityEffect(widget)
    effect.setOpacity(0.0)
    widget.setGraphicsEffect(effect)
    anim = QPropertyAnimation(effect, b"opacity", widget)
    anim.setDuration(duration)
    anim.setStartValue(0.0)
    anim.setEndValue(1.0)
    anim.setEasingCurve(EASE)

    def done():
        try:
            if widget.graphicsEffect() is effect:
                widget.setGraphicsEffect(None)
        except RuntimeError:
            pass

    anim.finished.connect(done)
    if delay:
        QTimer.singleShot(delay, anim.start)
    else:
        anim.start()


# ---------------------------------------------------------------------------
# Karten heben sich beim Überfahren leicht an


class HoverLift(QObject):
    """Animiert den Schatten eines Widgets beim Überfahren mit der Maus (wie eine Karte, die sich hebt)."""

    def __init__(self, widget: QWidget, rest=(18, 2, 14), hover=(34, 8, 30)):
        super().__init__(widget)
        self.rest, self.hover = rest, hover
        self.effect = QGraphicsDropShadowEffect(widget)
        self.effect.setColor(QColor(16, 24, 40, rest[2]))
        self.effect.setBlurRadius(rest[0])
        self.effect.setOffset(0, rest[1])
        widget.setGraphicsEffect(self.effect)
        self.anim = QVariantAnimation(self, duration=NORMAL, easingCurve=EASE)
        self.anim.valueChanged.connect(self._apply)
        self._t = 0.0
        widget.installEventFilter(self)

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Enter:
            self._go(1.0)
        elif event.type() == QEvent.Leave:
            self._go(0.0)
        return False

    def _go(self, target: float) -> None:
        self.anim.stop()
        self.anim.setStartValue(self._t)
        self.anim.setEndValue(target)
        self.anim.start()

    def _apply(self, t) -> None:
        self._t = t = float(t)
        lerp = lambda a, b: a + (b - a) * t  # noqa: E731
        self.effect.setBlurRadius(lerp(self.rest[0], self.hover[0]))
        self.effect.setOffset(0, lerp(self.rest[1], self.hover[1]))
        self.effect.setColor(QColor(16, 24, 40, round(lerp(self.rest[2], self.hover[2]))))


# ---------------------------------------------------------------------------
# Schalter im iOS-Stil


class ToggleSwitch(QAbstractButton):
    """Ein-/Aus-Schalter mit gleitendem Knopf."""

    def __init__(self, parent: QWidget | None = None, accent: str = "#34C759"):
        super().__init__(parent)
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self._accent = QColor(accent)
        self._pos = 0.0
        self._anim = QPropertyAnimation(self, b"knob", self)
        self._anim.setDuration(220)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self.toggled.connect(self._animate)

    def sizeHint(self) -> QSize:
        return QSize(46, 28)

    def _get_knob(self) -> float:
        return self._pos

    def _set_knob(self, value: float) -> None:
        self._pos = value
        self.update()

    knob = Property(float, _get_knob, _set_knob)

    def setChecked(self, on: bool) -> None:  # noqa: N802 – ohne Animation beim Laden
        super().setChecked(on)
        self._anim.stop()
        self._set_knob(1.0 if on else 0.0)

    def _animate(self, on: bool) -> None:
        self._anim.stop()
        self._anim.setStartValue(self._pos)
        self._anim.setEndValue(1.0 if on else 0.0)
        self._anim.start()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(1, 1, self.width() - 2, self.height() - 2)
        off = QColor("#E3E3E8")
        t = self._pos
        track = QColor(
            round(off.red() + (self._accent.red() - off.red()) * t),
            round(off.green() + (self._accent.green() - off.green()) * t),
            round(off.blue() + (self._accent.blue() - off.blue()) * t),
        )
        if not self.isEnabled():
            track.setAlpha(110)
        p.setPen(Qt.NoPen)
        p.setBrush(track)
        p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        d = r.height() - 4
        x = r.left() + 2 + (r.width() - d - 4) * t
        p.setBrush(QColor(0, 0, 0, 28))
        p.drawEllipse(QRectF(x, r.top() + 3, d, d))
        p.setBrush(QColor("#FFFFFF"))
        p.drawEllipse(QRectF(x, r.top() + 2, d, d))
        p.end()


# ---------------------------------------------------------------------------
# Aktivitätsanzeige und Ergebnis-Symbol


class Spinner(QWidget):
    """Aktivitätsanzeige im macOS-Stil (zwölf Speichen, die nacheinander aufleuchten)."""

    def __init__(self, size: int = 32, color: str = "#6E6E73", parent: QWidget | None = None):
        super().__init__(parent)
        self.setFixedSize(size, size)
        self._color = QColor(color)
        self._clock = QElapsedTimer()
        self._timer = QTimer(self, interval=1000 // 30)
        self._timer.timeout.connect(self.update)

    def start(self) -> None:
        self._clock.restart()
        self._timer.start()
        self.show()

    def stop(self) -> None:
        self._timer.stop()

    def paintEvent(self, _event):
        t = self._clock.elapsed() / 1000 if self._clock.isValid() else 0
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.translate(self.width() / 2, self.height() / 2)
        s = self.width() / 2
        head = int(t * 12) % 12
        for i in range(12):
            age = (head - i) % 12
            color = QColor(self._color)
            color.setAlphaF(max(0.15, 1.0 - age / 12))
            pen = QPen(color, max(2.0, s * 0.16), Qt.SolidLine, Qt.RoundCap)
            p.setPen(pen)
            p.save()
            p.rotate(i * 30)
            p.drawLine(QPointF(0, -s * 0.48), QPointF(0, -s * 0.9))
            p.restore()
        p.end()


class ResultBadge(QWidget):
    """Kreis mit Häkchen (Erfolg) oder Ausrufezeichen (Problem), wird animiert gezeichnet."""

    def __init__(self, size: int = 64, parent: QWidget | None = None):
        super().__init__(parent)
        self.setFixedSize(size, size)
        self.ok = True
        self._t = 0.0
        self._anim = QVariantAnimation(self, startValue=0.0, endValue=1.0, duration=SLOW,
                                       easingCurve=QEasingCurve.OutCubic)
        self._anim.valueChanged.connect(self._step)

    def play(self, ok: bool) -> None:
        self.ok = ok
        self._anim.stop()
        self._t = 0.0
        self._anim.start()

    def _step(self, value) -> None:
        self._t = float(value)
        self.update()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        t = self._t
        color = QColor("#34C759" if self.ok else "#FF9F0A")
        w = self.width()
        scale = 0.6 + 0.4 * min(1.0, t * 1.6)
        p.translate(w / 2, w / 2)
        p.scale(scale, scale)
        p.setPen(Qt.NoPen)
        color.setAlphaF(min(1.0, t * 2))
        p.setBrush(color)
        p.drawEllipse(QRectF(-w / 2 + 2, -w / 2 + 2, w - 4, w - 4))
        pen = QPen(QColor("#FFFFFF"), w * 0.09, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        p.setPen(pen)
        stroke = max(0.0, min(1.0, (t - 0.3) / 0.7))
        if self.ok:
            path = QPainterPath(QPointF(-w * 0.2, 0))
            pts = [QPointF(-w * 0.2, 0), QPointF(-w * 0.05, w * 0.15), QPointF(w * 0.22, -w * 0.15)]
            lengths = [math.dist((pts[0].x(), pts[0].y()), (pts[1].x(), pts[1].y())),
                       math.dist((pts[1].x(), pts[1].y()), (pts[2].x(), pts[2].y()))]
            total = sum(lengths) * stroke
            if total > 0:
                first = min(total, lengths[0]) / lengths[0]
                path.lineTo(pts[0] + (pts[1] - pts[0]) * first)
                if total > lengths[0]:
                    second = (total - lengths[0]) / lengths[1]
                    path.lineTo(pts[1] + (pts[2] - pts[1]) * second)
                p.drawPath(path)
        elif stroke > 0:
            p.drawLine(QPointF(0, -w * 0.2), QPointF(0, -w * 0.2 + w * 0.26 * stroke))
            if stroke > 0.8:
                p.drawPoint(QPointF(0, w * 0.2))
        p.end()


class PageDots(QWidget):
    """Seitenpunkte wie im Einrichtungsassistenten von macOS; der aktive Punkt ist länglich."""

    def __init__(self, count: int = 1, parent: QWidget | None = None):
        super().__init__(parent)
        self.count = count
        self._pos = 0.0
        self._anim = QVariantAnimation(self, duration=NORMAL, easingCurve=EASE)
        self._anim.valueChanged.connect(self._step)
        self.setFixedHeight(10)

    def set_count(self, count: int) -> None:
        self.count = count
        self.setFixedWidth(max(1, count) * 16 + 12)
        self.update()

    def set_index(self, index: int, animated: bool = True) -> None:
        self._anim.stop()
        if not animated:
            self._step(float(index))
            return
        self._anim.setStartValue(self._pos)
        self._anim.setEndValue(float(index))
        self._anim.start()

    def _step(self, value) -> None:
        self._pos = float(value)
        self.update()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        x = 0.0
        for i in range(self.count):
            near = max(0.0, 1.0 - abs(self._pos - i))  # 1 = aktiv
            w = 7 + 12 * near
            c = QColor("#C7C7CC")
            a = QColor("#1D1D1F")
            color = QColor(
                round(c.red() + (a.red() - c.red()) * near),
                round(c.green() + (a.green() - c.green()) * near),
                round(c.blue() + (a.blue() - c.blue()) * near))
            p.setBrush(color)
            p.drawRoundedRect(QRectF(x, 1.5, w, 7), 3.5, 3.5)
            x += w + 6
        p.end()


class Pill(QWidget):
    """Hervorhebung hinter dem gewählten Eintrag der Seitenleiste.

    Beim Wechsel blendet sie am alten Eintrag zügig aus und am neuen ein (Überblendung, kein Gleiten)."""

    moved = Signal()
    DURATION = 140

    def __init__(self, parent: QWidget, ghost: bool = False):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self._opacity = 1.0
        self._anim = QPropertyAnimation(self, b"opacity", self)
        self._anim.setDuration(self.DURATION)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        # Kopie am alten Eintrag, die ausblendet, während die eigentliche Hervorhebung einblendet
        self._ghost = None if ghost else Pill(parent, ghost=True)
        if self._ghost:
            self._ghost.hide()
            self._ghost._anim.finished.connect(self._ghost.hide)
        self.lower()

    def _get_opacity(self) -> float:
        return self._opacity

    def _set_opacity(self, value: float) -> None:
        self._opacity = value
        self.update()

    opacity = Property(float, _get_opacity, _set_opacity)

    def _fade(self, start: float, end: float) -> None:
        self._anim.stop()
        self._anim.setStartValue(start)
        self._anim.setEndValue(end)
        self._anim.start()

    def move_to(self, rect, animated: bool = True) -> None:
        old = self.geometry()
        if not animated or not self.isVisible() or old.isEmpty() or old == rect:
            self._anim.stop()
            self._set_opacity(1.0)
            self.setGeometry(rect)
            self.show()
            return
        ghost = self._ghost
        ghost.setGeometry(old)
        ghost.show()
        ghost.lower()
        ghost._fade(self._opacity, 0.0)
        self.setGeometry(rect)
        self._fade(0.0, 1.0)
        self.lower()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setOpacity(self._opacity)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -2)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 14))
        p.drawRoundedRect(r.translated(0, 1), 9, 9)
        p.setBrush(QColor("#FFFFFF"))
        p.drawRoundedRect(r, 9, 9)
        p.end()
