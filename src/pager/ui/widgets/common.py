"""Kleine, wiederverwendbare UI-Bausteine."""

from __future__ import annotations

from PySide6.QtCore import QCoreApplication, QEvent, QObject, QPoint, QRect, QSize, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractScrollArea, QAbstractSlider, QAbstractSpinBox, QComboBox, QFormLayout, QFrame,
    QGraphicsDropShadowEffect, QHBoxLayout, QLabel, QLayout, QPushButton,
    QScrollBar, QSizePolicy, QToolButton, QVBoxLayout, QWidget,
)

from pager.ui.motion import fade_in


def repolish(widget: QWidget) -> None:
    widget.style().unpolish(widget)
    widget.style().polish(widget)


def set_prop(widget: QWidget, name: str, value) -> None:
    widget.setProperty(name, value)
    repolish(widget)


def label(text: str = "", name: str | None = None, wrap: bool = False, rich: bool = False) -> QLabel:
    lbl = QLabel(text)
    if name:
        lbl.setObjectName(name)
    if wrap:
        lbl.setWordWrap(True)
    lbl.setTextFormat(Qt.RichText if rich else Qt.PlainText)
    return lbl


class FlowLayout(QLayout):
    """Layout, das Elemente wie Text umbricht (für Variablen-Chips)."""

    def __init__(self, parent: QWidget | None = None, spacing: int = 6, centered: bool = False):
        super().__init__(parent)
        self.centered = centered  # Zeilen mittig ausrichten
        self._items = []
        self._spacing = spacing
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, item):
        self._items.append(item)

    def count(self):
        return len(self._items)

    def itemAt(self, i):
        return self._items[i] if 0 <= i < len(self._items) else None

    def takeAt(self, i):
        return self._items.pop(i) if 0 <= i < len(self._items) else None

    def expandingDirections(self):
        return Qt.Orientation(0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, width):
        return self._layout(QRect(0, 0, width, 0), dry=True)

    def setGeometry(self, rect):
        super().setGeometry(rect)
        self._layout(rect, dry=False)

    def sizeHint(self):
        """Wunschgröße: alle Elemente in einer Zeile (bricht erst um, wenn der Platz fehlt)."""
        items = [i for i in self._items if i.widget() is None or not i.widget().isHidden()]
        if not items:
            return QSize(0, 0)
        hints = [i.sizeHint().expandedTo(i.minimumSize()) for i in items]
        return QSize(sum(h.width() for h in hints) + self._spacing * (len(hints) - 1),
                     max(h.height() for h in hints))

    def minimumSize(self):
        size = QSize()
        for item in self._items:
            size = size.expandedTo(item.minimumSize())
        return size

    def _layout(self, rect: QRect, dry: bool) -> int:
        rows: list[list] = [[]]
        x, line_w = rect.x(), 0
        for item in self._items:
            if item.widget() is not None and item.widget().isHidden():
                continue
            hint = item.sizeHint().expandedTo(item.minimumSize())
            if x + hint.width() > rect.right() + 1 and rows[-1]:
                rows.append([])
                x = rect.x()
            rows[-1].append((item, hint))
            x += hint.width() + self._spacing
        y = rect.y()
        for row in rows:
            if not row:
                continue
            width = sum(h.width() for _, h in row) + self._spacing * (len(row) - 1)
            x = rect.x() + (max(0, rect.width() - width) // 2 if self.centered else 0)
            line_h = max(h.height() for _, h in row)
            for item, hint in row:
                if not dry:
                    item.setGeometry(QRect(QPoint(x, y), hint))
                x += hint.width() + self._spacing
            y += line_h + self._spacing
        return max(0, y - self._spacing - rect.y())


class FlexLabel(QLabel):
    """Kurzer Text, der am liebsten in einer Zeile steht, bei wenig Platz aber umbricht – statt
    abgeschnitten zu werden oder das Fenster breiter zu zwingen (responsives Layout)."""

    def __init__(self, text: str = "", name: str | None = None):
        super().__init__(text)
        if name:
            self.setObjectName(name)
        self.setTextFormat(Qt.PlainText)
        self.setWordWrap(True)

    def sizeHint(self) -> QSize:
        hint = super().sizeHint()
        lines = self.text().splitlines() or [""]
        m = self.contentsMargins()
        width = max(self.fontMetrics().horizontalAdvance(line) for line in lines) + m.left() + m.right() + 2
        return QSize(width, max(hint.height(), self.heightForWidth(width)))


class ElideLabel(QLabel):
    """Einzeiliger Text, der bei wenig Platz mit „…“ gekürzt wird (voller Text als Tooltip)."""

    def __init__(self, text: str = "", name: str | None = None):
        super().__init__()
        if name:
            self.setObjectName(name)
        self.setTextFormat(Qt.PlainText)
        self._full = ""
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)
        self.setText(text)

    def setText(self, text: str) -> None:  # noqa: N802 – Qt-Name
        self._full = text or ""
        self.setToolTip(self._full if "\n" not in self._full else "")
        self._elide()

    def text(self) -> str:
        return self._full

    def _elide(self) -> None:
        shown = self.fontMetrics().elidedText(self._full, Qt.ElideRight, max(self.width(), 10))
        super().setText(shown if self.width() > 10 else self._full)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._elide()

    def sizeHint(self) -> QSize:
        return QSize(self.fontMetrics().horizontalAdvance(self._full) + 4, super().sizeHint().height())

    def minimumSizeHint(self) -> QSize:
        return QSize(min(60, self.sizeHint().width()), super().minimumSizeHint().height())


class ShrinkableCombos(QObject):
    """Auswahllisten mit sehr langen Einträgen dürfen schmaler werden als ihr längster Eintrag
    (die aufgeklappte Liste zeigt weiterhin alles). Einmal für die Anwendung installieren."""

    LIMIT = 300

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Polish and isinstance(obj, QComboBox) \
                and obj.sizeAdjustPolicy() == QComboBox.AdjustToContentsOnFirstShow \
                and obj.sizeHint().width() > self.LIMIT:
            obj.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
            obj.setMinimumContentsLength(16)
            obj.view().setMinimumWidth(obj.sizeHint().width())
        return False


def adapt_forms(root: QWidget, narrow: bool) -> None:
    """Formulare unter ``root``: bei wenig Platz steht die Beschriftung über dem Feld statt daneben."""
    policy = QFormLayout.WrapAllRows if narrow else QFormLayout.DontWrapRows
    for form in root.findChildren(QFormLayout):
        if form.rowWrapPolicy() != policy:
            form.setRowWrapPolicy(policy)


def button(text: str, variant: str | None = None, tooltip: str = "") -> QPushButton:
    btn = QPushButton(text)
    if variant:
        btn.setProperty("variant", variant)
    btn.setCursor(Qt.PointingHandCursor)
    if tooltip:
        btn.setToolTip(tooltip)
    return btn


def clear_layout(layout: QLayout) -> None:
    while layout.count():
        item = layout.takeAt(0)
        if w := item.widget():
            w.setParent(None)
            w.deleteLater()
        elif child := item.layout():
            clear_layout(child)


def hline() -> QFrame:
    line = QFrame()
    line.setFixedHeight(1)
    line.setStyleSheet("background: #E5E5EA;")
    return line


class HelpPopup(QWidget):
    """Ausführliche Erklärung zu einem „?“-Button: heller Kasten mit Rahmen und Schatten, schließt beim
    Klick daneben."""

    def __init__(self, text: str, title: str = "", parent: QWidget | None = None):
        super().__init__(parent, Qt.Popup | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setAttribute(Qt.WA_TranslucentBackground)  # nur der Kasten ist sichtbar
        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 10, 14, 18)  # Platz für den Schatten
        box = QFrame()
        box.setObjectName("HelpPopup")
        effect = QGraphicsDropShadowEffect(box)
        effect.setBlurRadius(28)
        effect.setOffset(0, 6)
        effect.setColor(QColor(16, 24, 40, 60))
        box.setGraphicsEffect(effect)
        outer.addWidget(box)
        lay = QVBoxLayout(box)
        lay.setContentsMargins(18, 14, 18, 16)
        lay.setSpacing(8)
        if title:
            lay.addWidget(label(title, "HelpTitle"))
        body = label(text, "HelpText", wrap=True, rich="<" in text)
        body.setOpenExternalLinks(True)
        body.setFixedWidth(340)
        lay.addWidget(body)


class HelpButton(QToolButton):
    """Kleines „?“ neben einer kurzen Erklärung: Ein Klick zeigt die ausführliche Fassung."""

    def __init__(self, text: str, title: str = "", parent: QWidget | None = None):
        super().__init__(parent)
        self.help_text, self.help_title = text, title
        self.setObjectName("HelpButton")
        self.setText("?")
        self.setFixedSize(18, 18)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("Mehr dazu")
        self.setFocusPolicy(Qt.NoFocus)
        self.clicked.connect(self.show_help)

    def show_help(self) -> None:
        popup = HelpPopup(self.help_text, self.help_title, self)
        popup.adjustSize()
        pos = self.mapToGlobal(QPoint(-14, self.height() - 4))  # Kasten unter dem „?“ (Schattenrand abgezogen)
        screen = self.screen().availableGeometry() if self.screen() else None
        if screen is not None:
            pos.setX(min(pos.x(), screen.right() - popup.width() - 8))
            if pos.y() + popup.height() > screen.bottom():
                pos.setY(self.mapToGlobal(QPoint(0, 0)).y() - popup.height() + 8)
        popup.move(pos)
        popup.show()


def with_help(widget: QWidget, text: str, title: str = "") -> QWidget:
    """``widget`` mit einem „?“-Button rechts daneben (z. B. eine kurze Erklärung oder Überschrift)."""
    box = QWidget()
    lay = QHBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(6)
    lay.addWidget(widget)
    lay.addWidget(HelpButton(text, title), 0, Qt.AlignVCenter)
    lay.addStretch()
    return box


def hint(text: str, help_text: str = "", title: str = "") -> QWidget:
    """Kurze graue Erklärung, auf Wunsch mit „?“ für die ausführliche Fassung."""
    lbl = FlexLabel(text, "Faint")  # eine Zeile, bricht bei schmalem Fenster um
    if not help_text:
        return lbl
    box = QWidget()
    lay = QHBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(6)
    lay.addWidget(lbl)
    lay.addWidget(HelpButton(help_text, title), 0, Qt.AlignTop)
    lay.addStretch(1)  # „?“ direkt hinter dem Text
    return box


class Card(QFrame):
    def __init__(self, parent: QWidget | None = None, margins: int = 24, spacing: int = 14):
        super().__init__(parent)
        self.setObjectName("Card")
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(margins, margins, margins, margins)
        self.body.setSpacing(spacing)


class Banner(QFrame):
    ICONS = {"info": "ℹ️", "warning": "⚠️", "error": "⛔", "success": "✅"}

    def __init__(self, kind: str = "info", text: str = "", parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("Banner")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 10)
        lay.setSpacing(10)
        self.icon = label()
        self.icon.setAlignment(Qt.AlignTop)
        self.text = label(wrap=True)
        self.text.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.text.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        lay.addWidget(self.icon)
        lay.addWidget(self.text, 1)
        self.show_message(kind, text)

    def show_message(self, kind: str, text: str) -> None:
        appearing = bool(text) and self.isHidden() and self.parentWidget() is not None \
            and self.parentWidget().isVisible()
        set_prop(self, "kind", kind)
        self.icon.setText(self.ICONS.get(kind, ""))
        self.text.setText(text)
        self.setVisible(bool(text))
        if appearing:
            fade_in(self, 240)


class WheelScrollsPage(QObject):
    """Mausrad über Eingabefeldern mit Werten blättert immer die Seite – es verstellt nie den Wert.

    Betrifft Auswahllisten (QComboBox), Zahlenfelder (QSpinBox, QDoubleSpinBox), Datumsfelder (QDateEdit)
    und Schieberegler (QSlider). Wird einmal für die ganze Anwendung installiert
    (``app.installEventFilter``). Die geöffnete Liste einer Auswahl lässt sich weiterhin mit dem
    Mausrad durchblättern. Liegt das Feld in keiner scrollbaren Seite, passiert nichts.
    """

    GUARDED = (QComboBox, QAbstractSpinBox, QAbstractSlider)

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Wheel and isinstance(obj, self.GUARDED) \
                and not isinstance(obj, QScrollBar):
            area = obj.parentWidget()
            while area is not None and not isinstance(area, QAbstractScrollArea):
                area = area.parentWidget()
            if area is not None:
                bar = area.verticalScrollBar()
                if event.angleDelta().x() and not event.angleDelta().y():
                    bar = area.horizontalScrollBar()
                QCoreApplication.sendEvent(bar, event)
            return True  # das Feld selbst bekommt das Mausrad nie
        return False
