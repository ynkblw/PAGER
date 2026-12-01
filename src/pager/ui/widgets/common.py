"""Kleine, wiederverwendbare UI-Bausteine."""

from __future__ import annotations

from PySide6.QtCore import QCoreApplication, QEvent, QObject, QPoint, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractScrollArea, QComboBox, QFrame, QGraphicsDropShadowEffect, QHBoxLayout, QLabel, QLayout, QPushButton,
    QSizePolicy, QToolButton, QVBoxLayout, QWidget,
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
    lbl = label(text, "Faint", wrap=True)
    if not help_text:
        return lbl
    lbl.setWordWrap(False)  # kurze Zeile, „?“ direkt dahinter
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
    """Mausrad über einer Auswahlliste (QComboBox) blättert die Seite statt den Wert zu ändern.

    Wird einmal für die ganze Anwendung installiert (``app.installEventFilter``). Die geöffnete
    Liste einer Auswahl lässt sich weiterhin mit dem Mausrad durchblättern.
    """

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Wheel and isinstance(obj, QComboBox):
            area = obj.parentWidget()
            while area is not None and not isinstance(area, QAbstractScrollArea):
                area = area.parentWidget()
            if area is not None:
                bar = area.verticalScrollBar()
                if event.angleDelta().x() and not event.angleDelta().y():
                    bar = area.horizontalScrollBar()
                QCoreApplication.sendEvent(bar, event)
            return True  # die Auswahl selbst bekommt das Mausrad nie
        return False
