"""Farben, Schriften und Stylesheet."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QIcon, QPalette, QPixmap
from PySide6.QtWidgets import QApplication, QGraphicsDropShadowEffect, QWidget

RESOURCES = Path(__file__).resolve().parent.parent / "resources"

C = {
    "bg": "#F5F5F7",
    "surface": "#FFFFFF",
    "surface_alt": "#F7F7F9",
    "border": "#E5E5EA",
    "border_strong": "#D1D1D6",
    "text": "#1D1D1F",
    "muted": "#6E6E73",
    "faint": "#8E8E93",
    "accent": "#0A6CFF",
    "accent_hover": "#005EE6",
    "accent_pressed": "#0050C8",
    "accent_soft": "#EAF2FF",
    "sidebar": "#E2EAF6",  # leichter Blauton
    "sidebar_hover": "#D5E0F0",
    "sidebar_active": "#FFFFFF",
    "sidebar_text": "#3A3A3C",
    "success": "#1E9E5A",
    "success_soft": "#E6F6EC",
    "warning": "#B26B00",
    "warning_soft": "#FFF6E5",
    "danger": "#D93025",
    "danger_soft": "#FDEDEC",
    # Lila = Erkennungsfarbe des Entwicklermodus (nur für Entwickleroptionen verwenden)
    "dev": "#7C3AED",
    "dev_hover": "#6D28D9",
    "dev_soft": "#F3EEFF",
    "dev_border": "#C4B0F7",
}


def app_icon() -> QIcon:
    """App-Icon in mehreren Größen – Windows wählt für Titelleiste und Taskleiste sonst eine schlecht
    verkleinerte Fassung des 1024-px-Bildes oder gar keine."""
    source = QPixmap(str(RESOURCES / "app-icon.png"))
    icon = QIcon()
    if source.isNull():
        return icon
    for size in (16, 20, 24, 32, 40, 48, 64, 96, 128, 256, 512):
        icon.addPixmap(source.scaled(size, size, Qt.IgnoreAspectRatio, Qt.SmoothTransformation))
    icon.addPixmap(source)
    return icon


def brand_logo(width: int, ratio: float = 1.0) -> QPixmap:
    """ATLAS-AI-Schriftzug oben in der Seitenleiste, scharf auch auf hochauflösenden Bildschirmen."""
    pix = QPixmap(str(RESOURCES / "atlas-ai.png"))
    if pix.isNull():
        return pix
    scaled = pix.scaledToWidth(int(width * ratio), Qt.SmoothTransformation)
    scaled.setDevicePixelRatio(ratio)
    return scaled


def brand_wordmark(width: int, ratio: float = 1.0) -> QPixmap:
    """„PAGER“ im Stil des ATLAS-AI-Schriftzugs (siehe ``scripts/make_wordmark.py``)."""
    pix = QPixmap(str(RESOURCES / "pager-wordmark.png"))
    if pix.isNull():
        return pix
    scaled = pix.scaledToWidth(int(width * ratio), Qt.SmoothTransformation)
    scaled.setDevicePixelRatio(ratio)
    return scaled


def shadow(widget: QWidget, blur: int = 24, y: int = 4, alpha: int = 22) -> None:
    effect = QGraphicsDropShadowEffect(widget)
    effect.setBlurRadius(blur)
    effect.setOffset(0, y)
    effect.setColor(QColor(16, 24, 40, alpha))
    widget.setGraphicsEffect(effect)


def apply(app: QApplication) -> None:
    app.setStyle("Fusion")
    if sys.platform == "darwin":
        font = QFontDatabase.systemFont(QFontDatabase.GeneralFont)  # San Francisco
        font.setPointSizeF(13)
    else:
        font = QFont()
        font.setFamilies(["Segoe UI Variable Text", "Segoe UI", "Inter", "Helvetica Neue", "Arial"])
        font.setPointSizeF(10)
    font.setHintingPreference(QFont.PreferNoHinting)
    app.setFont(font)

    pal = app.palette()
    pal.setColor(QPalette.Window, QColor(C["bg"]))
    pal.setColor(QPalette.Base, QColor(C["surface"]))
    pal.setColor(QPalette.Text, QColor(C["text"]))
    pal.setColor(QPalette.WindowText, QColor(C["text"]))
    pal.setColor(QPalette.Highlight, QColor(C["accent"]))
    pal.setColor(QPalette.HighlightedText, QColor("#FFFFFF"))
    pal.setColor(QPalette.PlaceholderText, QColor("#A1A1A6"))
    pal.setColor(QPalette.ToolTipBase, QColor("#2C2C2E"))
    pal.setColor(QPalette.ToolTipText, QColor("#FFFFFF"))
    app.setPalette(pal)
    app.setStyleSheet(STYLESHEET)


STYLESHEET = f"""
* {{ outline: none; }}
QWidget {{ color: {C['text']}; }}
QMainWindow, #Page {{ background: {C['bg']}; }}
QToolTip {{ background: #2C2C2E; color: white; border: none; padding: 6px 9px; border-radius: 7px; }}

/* ---------- Seitenleiste ---------- */
#Sidebar {{ background: {C['sidebar']}; border-right: 1px solid #CCD8EA; }}
#Sidebar QLabel {{ color: {C['sidebar_text']}; background: transparent; }}
#LogoSub {{ color: {C['faint']}; font-size: 8.5pt; }}
#SidebarSection {{ color: {C['faint']}; font-size: 8pt; font-weight: 600; padding-left: 12px; }}
#NavButton {{
    text-align: left; padding: 9px 12px; border: none; border-radius: 9px;
    color: {C['sidebar_text']}; background: transparent; font-weight: 500;
}}
#NavButton:hover {{ background: rgba(20, 70, 150, 0.07); }}
#NavButton:checked {{ background: transparent; color: {C['text']}; font-weight: 600; }}
#NavButton:disabled {{ color: #AEAEB2; }}
#Sidebar #NavBadge {{
    background: {C['danger']}; color: white; border-radius: 7px; padding: 0 4px; font-size: 7pt; font-weight: 700;
}}
#StatusBox {{ background: rgba(255, 255, 255, 0.6); border: 1px solid rgba(20, 70, 150, 0.10); border-radius: 12px; }}
#StatusTitle {{ color: {C['text']}; font-weight: 600; }}
#StatusText {{ font-size: 8.5pt; color: {C['muted']}; }}

/* ---------- Typografie ---------- */
#H1 {{ font-size: 21pt; font-weight: 700; }}
#H2 {{ font-size: 14pt; font-weight: 650; }}
#H3 {{ font-size: 11pt; font-weight: 650; }}
#Hero {{ font-size: 24pt; font-weight: 700; }}
#Muted {{ color: {C['muted']}; }}
#Faint {{ color: {C['faint']}; font-size: 9pt; }}
#Error {{ color: {C['danger']}; font-size: 9pt; }}
#Required {{ color: {C['danger']}; }}

/* ---------- Karten ---------- */
#Card {{ background: {C['surface']}; border: 1px solid rgba(0, 0, 0, 0.06); border-radius: 16px; }}
#WorkflowCard {{ background: {C['surface']}; border: 1px solid rgba(0, 0, 0, 0.06); border-radius: 16px; }}
#WorkflowCard:hover {{ border: 1px solid rgba(10, 108, 255, 0.45); }}
#IconBubble {{ border-radius: 13px; font-size: 20pt; }}
#Chip {{
    background: {C['accent_soft']}; color: {C['accent']}; border-radius: 10px;
    padding: 3px 10px; font-size: 8.5pt; font-weight: 600;
}}
#ChipNeutral {{
    background: {C['surface_alt']}; color: {C['muted']}; border: 1px solid {C['border']};
    border-radius: 10px; padding: 2px 10px; font-size: 8.5pt;
}}
#Banner[kind="warning"] {{ background: {C['warning_soft']}; border: 1px solid #F5DDAE; border-radius: 12px; }}
#Banner[kind="error"] {{ background: {C['danger_soft']}; border: 1px solid #F5C6C2; border-radius: 12px; }}
#Banner[kind="success"] {{ background: {C['success_soft']}; border: 1px solid #BDE5CC; border-radius: 12px; }}
#Banner[kind="info"] {{ background: {C['accent_soft']}; border: 1px solid #CFE0FF; border-radius: 12px; }}
#Banner QLabel {{ background: transparent; }}
#SetupHero {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #FFFFFF, stop:1 #EEF4FF);
    border: 1px solid rgba(10, 108, 255, 0.16); border-radius: 18px;
}}
#SetupHero QLabel {{ background: transparent; }}

/* ---------- Buttons ---------- */
QPushButton {{
    background: {C['surface']}; border: 1px solid {C['border_strong']}; border-radius: 9px;
    padding: 7px 16px; font-weight: 500;
}}
QPushButton:hover {{ background: #FAFAFC; border-color: #BCBCC2; }}
QPushButton:pressed {{ background: {C['border']}; }}
QPushButton:disabled {{ color: #AEAEB2; background: {C['surface_alt']}; border-color: {C['border']}; }}
QPushButton[variant="primary"] {{
    background: {C['accent']}; color: white; border: 1px solid {C['accent']}; font-weight: 600;
}}
QPushButton[variant="primary"]:hover {{ background: {C['accent_hover']}; border-color: {C['accent_hover']}; }}
QPushButton[variant="primary"]:pressed {{ background: {C['accent_pressed']}; }}
QPushButton[variant="primary"]:disabled {{ background: #A8C8FF; border-color: #A8C8FF; color: white; }}
QPushButton[variant="danger"] {{ color: {C['danger']}; border-color: #F0BDB8; }}
QPushButton[variant="danger"]:hover {{ background: {C['danger_soft']}; }}
QPushButton[variant="danger"]:disabled {{ color: {C['faint']}; border-color: {C['border']}; background: {C['surface_alt']}; }}
QPushButton#MenuButton::menu-indicator {{ image: none; width: 0; }}
QPushButton[variant="ghost"] {{ background: transparent; border: none; color: {C['muted']}; padding: 6px 10px; }}
QPushButton[variant="ghost"]:hover {{ color: {C['accent']}; background: {C['accent_soft']}; }}
QPushButton[variant="ghost"]:checked {{ color: {C['accent']}; background: {C['accent_soft']}; }}
QPushButton[variant="link"] {{ background: transparent; border: none; color: {C['accent']}; padding: 2px 4px; }}
QPushButton[variant="link"]:hover {{ text-decoration: underline; }}
QPushButton[variant="segment"] {{ padding: 8px 18px; min-width: 44px; }}
QPushButton[variant="segment"]:checked {{
    background: {C['accent_soft']}; border: 1px solid {C['accent']}; color: {C['accent']}; font-weight: 600;
}}
QPushButton[variant="large"] {{
    background: {C['accent']}; color: white; border: none; border-radius: 11px;
    padding: 10px 28px; font-weight: 600; font-size: 11pt;
}}
QPushButton[variant="large"]:hover {{ background: {C['accent_hover']}; }}
QPushButton[variant="large"]:pressed {{ background: {C['accent_pressed']}; }}
QPushButton[variant="large"]:disabled {{ background: #A8C8FF; }}

/* ---------- Eingaben ---------- */
QLineEdit, QPlainTextEdit, QTextEdit, QComboBox, QDateEdit, QSpinBox {{
    background: {C['surface']}; border: 1px solid {C['border_strong']}; border-radius: 9px;
    padding: 7px 10px; selection-background-color: #B3D3FF; selection-color: {C['text']};
}}
QLineEdit:hover, QPlainTextEdit:hover, QComboBox:hover, QSpinBox:hover, QDateEdit:hover {{ border-color: #BCBCC2; }}
QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus, QComboBox:focus, QDateEdit:focus, QSpinBox:focus {{
    border: 1px solid {C['accent']}; background: #FFFFFF;
}}
QLineEdit[invalid="true"], QPlainTextEdit[invalid="true"] {{ border: 1px solid {C['danger']}; }}
QLineEdit:read-only {{ background: {C['surface_alt']}; color: {C['muted']}; }}
QLineEdit#BigInput {{ padding: 11px 14px; font-size: 12pt; border-radius: 11px; }}
QComboBox::drop-down {{ border: none; width: 26px; }}
QComboBox QAbstractItemView {{
    background: white; border: 1px solid {C['border']}; selection-background-color: {C['accent_soft']};
    selection-color: {C['text']}; padding: 4px; border-radius: 8px;
}}
QCheckBox, QRadioButton {{ spacing: 8px; background: transparent; }}
QCheckBox::indicator, QRadioButton::indicator {{ width: 18px; height: 18px; }}
QCheckBox::indicator {{ border: 1px solid {C['border_strong']}; border-radius: 5px; background: white; }}
QCheckBox::indicator:hover {{ border-color: {C['accent']}; }}
QCheckBox::indicator:checked {{ background: {C['accent']}; border-color: {C['accent']}; image: url({(RESOURCES / 'check.svg').as_posix()}); }}
QRadioButton::indicator {{ width: 16px; height: 16px; border: 1px solid {C['border_strong']}; border-radius: 9px; background: white; }}
QRadioButton::indicator:checked {{ width: 18px; height: 18px; border: none; background: transparent; image: url({(RESOURCES / 'radio.svg').as_posix()}); }}

#OptionCard {{ background: {C['surface']}; border: 1px solid {C['border']}; border-radius: 12px; }}
#OptionCard:hover {{ border-color: #BCBCC2; }}
#OptionCard[selected="true"] {{ background: {C['accent_soft']}; border: 1px solid {C['accent']}; }}
#OptionCard QLabel {{ background: transparent; }}

#DropZone {{
    background: {C['surface_alt']}; border: 2px dashed {C['border_strong']}; border-radius: 14px;
}}
#DropZone[active="true"] {{ background: {C['accent_soft']}; border-color: {C['accent']}; }}
#DropZone QLabel {{ background: transparent; }}
#FileRow {{ background: {C['surface']}; border: 1px solid {C['border']}; border-radius: 10px; }}
#FileRow QLabel {{ background: transparent; }}

/* ---------- Stepper ---------- */
#Stepper {{ background: transparent; }}
#StepItem {{ border-radius: 11px; background: transparent; }}
#StepItem:hover {{ background: rgba(0, 0, 0, 0.035); }}
#StepItem QLabel {{ background: transparent; }}
#StepDot {{
    border-radius: 14px; font-weight: 700; font-size: 9pt;
    background: {C['surface']}; border: 2px solid {C['border_strong']}; color: {C['faint']};
}}
#StepDot[state="current"] {{ background: {C['accent']}; border-color: {C['accent']}; color: white; }}
#StepDot[state="done"] {{ background: {C['success_soft']}; border-color: {C['success']}; color: {C['success']}; }}
#StepTitle[state="current"] {{ font-weight: 650; color: {C['text']}; }}
#StepTitle[state="upcoming"] {{ color: {C['faint']}; }}
#StepTitle[state="done"] {{ color: {C['muted']}; }}

/* ---------- Diverses ---------- */
QScrollArea {{ background: transparent; border: none; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 9px; margin: 4px 1px; }}
QScrollBar::handle:vertical {{ background: rgba(0, 0, 0, 0.18); border-radius: 3px; min-height: 30px; margin: 0 1px; }}
QScrollBar::handle:vertical:hover {{ background: rgba(0, 0, 0, 0.32); }}
QScrollBar:horizontal {{ background: transparent; height: 9px; margin: 1px 4px; }}
QScrollBar::handle:horizontal {{ background: rgba(0, 0, 0, 0.18); border-radius: 3px; min-width: 30px; margin: 1px 0; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
QProgressBar {{ background: rgba(0, 0, 0, 0.07); border: none; border-radius: 2px; max-height: 4px; }}
QProgressBar::chunk {{ background: {C['accent']}; border-radius: 2px; }}
QTextBrowser {{ background: {C['surface']}; border: none; padding: 8px; }}
QTableWidget {{
    background: {C['surface']}; border: none; gridline-color: transparent;
    selection-background-color: {C['accent_soft']}; selection-color: {C['text']};
}}
QTableWidget::item {{ padding: 8px; border-bottom: 1px solid {C['border']}; }}
QHeaderView::section {{
    background: {C['surface']}; color: {C['muted']}; border: none; border-bottom: 1px solid {C['border']};
    padding: 10px 8px; font-weight: 600;
}}
QSlider::groove:horizontal {{ height: 4px; background: {C['border']}; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {C['accent']}; border-radius: 2px; }}
QSlider::handle:horizontal {{
    background: white; border: 1px solid {C['border_strong']}; width: 20px; margin: -8px 0; border-radius: 10px;
}}
QMessageBox QLabel {{ min-width: 320px; }}

/* ---------- Menüs ---------- */
QMenu {{ background: white; border: 1px solid {C['border']}; border-radius: 10px; padding: 5px; }}
QMenu::item {{ padding: 7px 22px 7px 12px; border-radius: 6px; }}
QMenu::item:selected {{ background: {C['accent']}; color: white; }}
QMenu::separator {{ height: 1px; background: {C['border']}; margin: 4px 8px; }}

/* ---------- Editor ---------- */
QTreeWidget#Outline {{ background: transparent; border: none; show-decoration-selected: 0; }}
QTreeWidget#Outline::item {{ padding: 7px 6px; border-radius: 8px; margin: 1px 0; }}
QTreeWidget#Outline::item:hover {{ background: rgba(0, 0, 0, 0.035); }}
QTreeWidget#Outline::item:selected {{ background: {C['accent_soft']}; color: {C['text']}; }}
QTreeWidget#Outline::branch, QTreeWidget#Outline::branch:selected {{ background: transparent; }}
#EmojiButton {{
    font-size: 22pt; background: {C['surface']}; border: 1px solid {C['border_strong']}; border-radius: 12px;
}}
#EmojiButton:hover {{ border-color: {C['accent']}; }}
#EmojiButton::menu-indicator {{ image: none; width: 0; }}
#EmojiCell {{ font-size: 16pt; border: none; border-radius: 7px; background: transparent; }}
#EmojiCell:hover {{ background: {C['accent_soft']}; }}
QPushButton#VarChip {{
    background: {C['accent_soft']}; color: {C['accent']}; border: 1px solid #CFE0FF;
    border-radius: 13px; padding: 4px 12px; font-size: 9pt; font-weight: 500;
}}
QPushButton#VarChip:hover {{ background: #DCEAFF; border-color: {C['accent']}; }}
QTableWidget#OptionsTable {{ border: 1px solid {C['border']}; border-radius: 10px; }}
QTableWidget#OptionsTable::item {{ padding: 4px 8px; }}
QListWidget#WorkflowList {{
    background: {C['surface']}; border: 1px solid {C['border']}; border-radius: 12px; padding: 4px;
}}
QListWidget#WorkflowList::item {{ padding: 10px 8px; border-radius: 8px; }}
QListWidget#WorkflowList::item:hover {{ background: {C['surface_alt']}; }}
QListWidget#WorkflowList::item:selected {{ background: {C['accent_soft']}; color: {C['text']}; }}
QListWidget {{ background: {C['surface']}; border: 1px solid {C['border']}; border-radius: 10px; }}

/* ---------- Entwicklerprotokoll ---------- */
#DevLog {{ background: #1C1C1E; border: 1px solid {C['dev']}; border-radius: 12px; }}
#DevLog QLabel {{ background: transparent; color: #AEAEB2; }}
#DevLogTitle {{ color: #D8C8FF; font-weight: 600; font-size: 9pt; }}
QListWidget#DevLogList {{
    background: transparent; border: none; color: #D1D1D6; padding: 0 2px;
    font-family: "SF Mono", Menlo, Consolas, monospace; font-size: 9pt;
}}
QListWidget#DevLogList::item {{ padding: 2px 4px; border: none; }}
QListWidget#DevLogList QScrollBar::handle:vertical {{ background: rgba(255, 255, 255, 0.22); }}
QPushButton#DevLogButton {{ background: transparent; border: none; color: #8E8E93; padding: 2px 6px; font-size: 9pt; }}
QPushButton#DevLogButton:hover {{ color: #D8C8FF; }}
#DevBadge, #Sidebar #DevBadge, #Assistant #DevBadge, #CliWindow #DevBadge {{
    background: {C['dev']}; color: white; border-radius: 8px; padding: 2px 8px; font-size: 8pt; font-weight: 600;
}}

/* ---------- Agent-Fenster ---------- */
QPlainTextEdit#AgentOutput {{
    background: #1C1C1E; color: #E5E5EA; border: 1px solid #2C2C2E; border-radius: 12px; padding: 10px 12px;
    selection-background-color: #0A6CFF;
}}
QPlainTextEdit#AgentRaw {{
    background: #111113; color: #9A9AA0; border: 1px solid {C['dev']}; border-radius: 12px; padding: 8px 10px;
}}
QPlainTextEdit#AgentInput {{ border-radius: 12px; }}
QSplitter::handle {{ background: transparent; height: 8px; }}
#AgentDot {{ font-size: 12pt; color: {C['faint']}; }}
#AgentDot[state="connecting"] {{ color: {C['warning']}; }}
#AgentDot[state="ready"] {{ color: {C['success']}; }}
#AgentDot[state="busy"] {{ color: {C['accent']}; }}
#AgentDot[state="error"] {{ color: {C['danger']}; }}
#PermissionPanel {{ background: {C['warning_soft']}; border: 1px solid #F5DDAE; border-radius: 12px; }}
#PermissionPanel QLabel {{ background: transparent; }}
#QuestionPanel {{ background: {C['accent_soft']}; border: 1px solid #CFE0FF; border-radius: 12px; }}
#QuestionPanel QLabel {{ background: transparent; }}
QListWidget#QuestionList {{ background: white; border: 1px solid #CFE0FF; border-radius: 8px; padding: 3px; }}
QListWidget#QuestionList::item {{ padding: 6px 8px; border-radius: 6px; }}
QListWidget#QuestionList::item:selected {{ background: {C['accent']}; color: white; }}
#SetupBox {{ background: {C['surface_alt']}; border: 1px solid {C['border']}; border-radius: 14px; }}
#SetupBox QLabel {{ background: transparent; }}
#CheckRow {{ background: {C['surface']}; border: 1px solid {C['border']}; border-radius: 11px; }}
#CheckRow QLabel {{ background: transparent; }}

/* ---------- Hilfe („?“) ---------- */
QToolButton#HelpButton {{
    background: {C['surface_alt']}; color: {C['muted']}; border: 1px solid {C['border_strong']}; border-radius: 9px;
    font-size: 8pt; font-weight: 700; padding: 0;
}}
QToolButton#HelpButton:hover {{ background: {C['accent_soft']}; color: {C['accent']}; border-color: {C['accent']}; }}
#HelpPopup {{ background: #FBFCFE; border: 1px solid #C9D6EA; border-radius: 14px; }}
#HelpPopup QLabel {{ background: transparent; }}
#HelpTitle {{ font-size: 11pt; font-weight: 650; color: {C['text']}; padding-bottom: 6px;
             border-bottom: 1px solid {C['border']}; }}
#HelpText {{ color: {C['text']}; }}

/* ---------- Chat ---------- */
#UserBubble {{ background: #E9EFF9; border-radius: 18px; }}
#UserBubble QLabel {{ background: transparent; }}
#ChatUserText {{ font-size: 11pt; color: {C['text']}; }}
#ChatAttachment {{ color: {C['accent']}; font-size: 9pt; font-weight: 600; }}
#ChatText {{ font-size: 11pt; color: {C['text']}; background: transparent; }}
#ChatActivity {{ color: {C['muted']}; font-size: 9pt; }}
#ChatThinking {{ color: {C['muted']}; font-size: 10pt; }}
#ChatHello {{ font-size: 24pt; font-weight: 600; color: {C['text']}; }}
#Coach {{ background: {C['accent_soft']}; border: 1px solid #C9DDFF; border-radius: 14px; }}
#Coach[kind="done"] {{ background: #E9F8EF; border-color: #BFE8CF; }}
#Coach[kind="failed"] {{ background: #FFF4E5; border-color: #FFD9A8; }}
#Coach QLabel {{ background: transparent; }}
#CoachIcon {{ font-size: 20pt; }}
#CoachStep {{ color: {C['accent']}; font-size: 8pt; font-weight: 700; letter-spacing: 0.5px; }}
#CoachTitle {{ font-size: 12pt; font-weight: 650; }}
#CoachText {{ color: {C['muted']}; }}
#IntroBig {{ font-size: 54pt; }}
#ChatHistory {{ background: transparent; border-right: 1px solid {C['border']}; }}
QListWidget#ChatList {{ background: transparent; border: none; }}
QListWidget#ChatList::item {{ padding: 8px 10px; border-radius: 8px; margin: 1px 0; color: {C['text']}; }}
QListWidget#ChatList::item:hover {{ background: {C['surface_alt']}; }}
QListWidget#ChatList::item:selected {{ background: {C['accent_soft']}; color: {C['text']}; }}
#ChatStatus {{ color: {C['faint']}; font-size: 9pt; padding-right: 6px; }}
#ChatStatus[state="ready"] {{ color: {C['success']}; }}
#ChatStatus[state="busy"] {{ color: {C['accent']}; }}
#ChatStatus[state="connecting"] {{ color: {C['warning']}; }}
#ChatStatus[state="error"] {{ color: {C['danger']}; }}
QPushButton[variant="suggestion"] {{
    background: {C['surface']}; border: 1px solid {C['border']}; border-radius: 16px; padding: 7px 14px;
    color: {C['muted']}; font-weight: 500;
}}
QPushButton[variant="suggestion"]:hover {{ border-color: {C['accent']}; color: {C['accent']}; background: {C['accent_soft']}; }}
#Composer {{ background: {C['surface']}; border: 1px solid {C['border_strong']}; border-radius: 22px; }}
#Composer QLabel {{ background: transparent; }}
QPlainTextEdit#ComposerInput {{ background: transparent; border: none; padding: 2px 2px; font-size: 11pt; }}
QPlainTextEdit#ComposerInput:focus {{ border: none; background: transparent; }}
QToolButton#ComposerAttach {{
    background: transparent; border: 1px solid {C['border_strong']}; border-radius: 15px; min-width: 30px;
    min-height: 30px; max-width: 30px; max-height: 30px; font-size: 14pt; color: {C['muted']};
}}
QToolButton#ComposerAttach:hover {{ border-color: {C['accent']}; color: {C['accent']}; background: {C['accent_soft']}; }}
QToolButton#ComposerSend {{
    background: {C['accent']}; color: white; border: none; border-radius: 16px; min-width: 32px; min-height: 32px;
    max-width: 32px; max-height: 32px; font-size: 13pt; font-weight: 700;
}}
QToolButton#ComposerSend:hover {{ background: {C['accent_hover']}; }}
QToolButton#ComposerSend:disabled {{ background: #C9DBF7; }}
QToolButton#ComposerSend[busy="true"] {{ background: {C['text']}; font-size: 10pt; }}
#ComposerChip {{ background: {C['accent_soft']}; border: 1px solid #CFE0FF; border-radius: 12px; }}
#ComposerChip QLabel {{ color: {C['accent']}; font-size: 9pt; font-weight: 600; }}
QToolButton#ChipRemove {{ background: transparent; border: none; color: {C['accent']}; font-size: 8pt; padding: 0 4px; }}

/* ---------- Lessons Learned ---------- */
#LessonCard {{ background: {C['surface']}; border: 1px solid rgba(0, 0, 0, 0.06); border-radius: 16px; }}
#LessonCard[status="entwurf"] {{ border: 1px dashed #C9B27A; }}
#LessonCard[recurred="true"] {{ border: 1px solid #F0BDB8; }}
#LessonCard QLabel {{ background: transparent; }}
#LessonCard[collapsible="true"]:hover {{ border-color: rgba(10, 108, 255, 0.35); }}
#LessonHead {{ background: transparent; }}
#LessonTitle {{ font-size: 11pt; font-weight: 650; }}
#Chevron {{ color: {C['faint']}; font-size: 12pt; }}
#LessonRecurred {{ background: {C['danger_soft']}; color: {C['danger']}; border-radius: 9px; padding: 2px 9px; font-size: 8.5pt; font-weight: 600; }}
#LessonStatus {{ border-radius: 9px; padding: 2px 9px; font-size: 8.5pt; font-weight: 600; }}
#LessonStatus[status="bestaetigt"] {{ background: {C['success_soft']}; color: {C['success']}; }}
#LessonStatus[status="entwurf"] {{ background: {C['warning_soft']}; color: {C['warning']}; }}
#LessonStatus[status="verworfen"], #LessonStatus[status="veraltet"] {{ background: {C['surface_alt']}; color: {C['faint']}; border: 1px solid {C['border']}; }}
#LessonScope {{ color: {C['accent']}; font-size: 9pt; }}
#DiffOld {{ background: {C['danger_soft']}; border: 1px solid #F5C6C2; border-radius: 10px; }}
#DiffNew {{ background: {C['success_soft']}; border: 1px solid #BDE5CC; border-radius: 10px; }}
#DiffOld QLabel, #DiffNew QLabel {{ background: transparent; }}
#DiffHead {{ font-size: 8pt; font-weight: 600; color: {C['muted']}; }}
#Code {{ font-family: "SF Mono", Menlo, Consolas, monospace; font-size: 9pt; }}
QPlainTextEdit#CodeEdit {{ font-family: "SF Mono", Menlo, Consolas, monospace; font-size: 9pt; }}

/* ---------- Einrichtungsassistent ---------- */
#Assistant {{ background: {C['surface']}; }}
#Assistant QLabel {{ background: transparent; }}
#AssistantFoot {{ background: {C['surface']}; border-top: 1px solid {C['border']}; }}
#ChoiceCard {{
    background: {C['surface']}; border: 1.5px solid {C['border']}; border-radius: 16px;
}}
#ChoiceCard:hover {{ border-color: #BCBCC2; }}
#ChoiceCard[selected="true"] {{ background: #F5F9FF; border: 2px solid {C['accent']}; }}
#ChoiceCard QLabel {{ background: transparent; }}
#ChoiceIcon {{ font-size: 30pt; }}
/* ---------- Entwicklermodus: Lila kennzeichnet alle Entwickleroptionen (devmode.mark) ---------- */
#DevCard {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #FFFFFF, stop:1 {C['dev_soft']});
    border: 1px solid {C['dev_border']}; border-radius: 16px;
}}
#DevCard QLabel {{ background: transparent; }}
QLabel[dev="true"] {{ color: {C['dev']}; }}
QPushButton[dev="true"] {{
    background: {C['dev_soft']}; color: {C['dev']}; border: 1px solid {C['dev_border']}; font-weight: 600;
}}
QPushButton[dev="true"]:hover {{ background: #EADFFF; border-color: {C['dev']}; }}
QPushButton[dev="true"]:pressed {{ background: #DDCCFF; }}
QPushButton[dev="true"]:disabled {{ color: #B9A6EE; border-color: #E2D8FB; background: #FAF7FF; }}
QPushButton[variant="ghost"][dev="true"] {{ background: transparent; border: 1px solid transparent; color: {C['dev']}; }}
QPushButton[variant="ghost"][dev="true"]:hover {{
    background: {C['dev_soft']}; border-color: {C['dev_border']}; color: {C['dev']};
}}
QPushButton[variant="ghost"][dev="true"]:checked {{ background: {C['dev_soft']}; border-color: {C['dev']}; color: {C['dev']}; }}
QPushButton[variant="link"][dev="true"] {{ background: transparent; border: none; color: {C['dev']}; }}
QPushButton[variant="link"][dev="true"]:hover {{ color: {C['dev_hover']}; }}
QPushButton#CliButton {{ padding: 7px 22px; border-radius: 16px; font-family: "SF Mono", Menlo, Consolas, monospace; }}
QLineEdit[dev="true"], QPlainTextEdit[dev="true"], QComboBox[dev="true"], QSpinBox[dev="true"] {{
    border: 1px solid {C['dev_border']};
}}
QLineEdit[dev="true"]:hover, QPlainTextEdit[dev="true"]:hover, QComboBox[dev="true"]:hover,
QSpinBox[dev="true"]:hover {{ border-color: {C['dev']}; }}
QLineEdit[dev="true"]:focus, QPlainTextEdit[dev="true"]:focus, QComboBox[dev="true"]:focus,
QSpinBox[dev="true"]:focus {{ border: 1px solid {C['dev']}; }}
#ChoiceCard[dev="true"]:hover {{ border-color: {C['dev_border']}; }}
#ChoiceCard[dev="true"][selected="true"] {{ background: {C['dev_soft']}; border: 2px solid {C['dev']}; }}
#CliWindow {{ background: {C['bg']}; }}
#CliState {{ color: {C['faint']}; font-size: 9pt; }}
#CliState[running="true"] {{ color: {C['dev']}; font-weight: 600; }}
QPlainTextEdit#CliOutput {{
    background: #140F20; color: #E6DEF7; border: 1px solid {C['dev']}; border-radius: 12px; padding: 8px 10px;
    selection-background-color: {C['dev']}; selection-color: white;
}}
QPlainTextEdit#CliOutput:focus {{ border: 1px solid {C['dev']}; background: #140F20; }}
QPlainTextEdit#CliOutput QScrollBar::handle:vertical, QPlainTextEdit#CliOutput QScrollBar::handle:horizontal {{
    background: rgba(216, 200, 255, 0.28);
}}
"""
