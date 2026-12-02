"""Chat: frei mit dem KI-Agenten schreiben – im Stil der Claude-Desktop-App.

* Nachrichten des Nutzers als Sprechblase rechts, Antworten des Agenten als Fließtext (Markdown).
* Eingabefeld unten mit Anhängen („+“ oder Drag & Drop), Enter sendet, Umschalt+Enter = neue Zeile.
* Rückfragen (Auswahlfragen) und Freigaben des Agenten erscheinen direkt über dem Eingabefeld.
* Der Agent kennt PAGER: Der mitgelieferte Skill „pager-hilfe“ beantwortet alle Fragen zur App.

Technisch eine normale Agent-Sitzung (ACP oder Demo) in einem eigenen Arbeitsordner (``core/chat.py``).
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QEvent, QObject, Qt, QTimer, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox,
    QPlainTextEdit, QScrollArea, QSizePolicy, QStackedWidget, QToolButton, QVBoxLayout, QWidget,
)

from pager.agent.events import (
    AgentEvent, Closed, Connected, Failed, PermissionRequest, QuestionAnswered, QuestionRequest, Status,
    TextChunk, ToolCall, TurnEnded, TurnFailed, TurnStarted,
)
from pager.agent.profiles import AgentSetupError, agent_available, create_session, login_command, open_in_terminal
from pager.agent.session import AgentSession
from pager.config import Settings, data_dir
from pager.core.chat import ChatWorkspace, compose_prompt, delete_chat, list_chats, resume_prompt
from pager.lessons import provision as lessons_provision
from pager.ui.markdown_view import CSS, to_html
from pager.ui.motion import Spinner
from pager.ui.widgets.agent_console import AgentBridge, PermissionPanel, QuestionPanel
from pager.ui.widgets.common import Banner, ElideLabel, button, clear_layout, label, set_prop
from pager.ui.widgets.editor_widgets import FlowLayout

COLUMN_WIDTH = 760  # Breite der Unterhaltung (wie in der Claude-App mittig)
SUGGESTIONS = [
    "Was kann PAGER alles?",
    "Workflow anlegen – wie?",
    "Wie funktioniert Lessons Learned?",
]
TOOL_DONE = {"completed": "✓", "failed": "✕"}


def chats_dir() -> Path:
    return data_dir() / "chats"


def _centered(widget: QWidget) -> QWidget:
    """Packt ``widget`` mittig in eine Zeile mit fester Höchstbreite."""
    row = QWidget()
    lay = QHBoxLayout(row)
    lay.setContentsMargins(24, 0, 24, 0)
    lay.addStretch(1)
    widget.setMaximumWidth(COLUMN_WIDTH)
    widget.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
    lay.addWidget(widget, 100)
    lay.addStretch(1)
    return row


# ---------------------------------------------------------------------------
# Nachrichten


class UserMessage(QWidget):
    def __init__(self, text: str, attachments: list[str]):
        super().__init__()
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.addStretch(1)
        bubble = QFrame()
        bubble.setObjectName("UserBubble")
        lay = QVBoxLayout(bubble)
        lay.setContentsMargins(16, 11, 16, 11)
        lay.setSpacing(6)
        for name in attachments:
            lay.addWidget(label(f"📎  {Path(name).name}", "ChatAttachment"))
        limit = int(COLUMN_WIDTH * 0.72)
        if text:
            body = label(text, "ChatUserText", wrap=True)
            body.setTextInteractionFlags(Qt.TextSelectableByMouse)
            body.ensurePolished()
            # Breite nach dem Text richten (umbrechen erst ab ~¾ der Spalte), sonst bricht Qt zu früh um
            longest = max(body.fontMetrics().horizontalAdvance(line) for line in text.splitlines() or [""])
            body.setMinimumWidth(min(longest + 4, limit))
            lay.addWidget(body)
        bubble.setMaximumWidth(limit + 32)
        row.addWidget(bubble)


class AssistantMessage(QWidget):
    """Antwort des Agenten: Arbeitsschritte (klein), „Denkt nach …“, Markdown-Text, Kopieren."""

    def __init__(self):
        super().__init__()
        self.text = ""
        self._tools: dict[str, QLabel] = {}
        self._titles: dict[str, str] = {}
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        self.activity = QVBoxLayout()
        self.activity.setSpacing(2)
        lay.addLayout(self.activity)

        think = QHBoxLayout()
        think.setSpacing(8)
        self.spinner = Spinner(16, "#0A6CFF")
        self.thinking = label("Denkt nach …", "ChatThinking")
        think.addWidget(self.spinner)
        think.addWidget(self.thinking)
        think.addStretch()
        self.think_row = QWidget()
        self.think_row.setLayout(think)
        lay.addWidget(self.think_row)

        self.body = QLabel()
        self.body.setObjectName("ChatText")
        self.body.setWordWrap(True)
        self.body.setTextFormat(Qt.RichText)
        self.body.setOpenExternalLinks(True)
        self.body.setTextInteractionFlags(Qt.TextSelectableByMouse | Qt.LinksAccessibleByMouse)
        self.body.hide()
        lay.addWidget(self.body)

        self.error = Banner("error")
        lay.addWidget(self.error)

        foot = QHBoxLayout()
        self.copy_btn = button("⧉  Kopieren", "ghost", "Antwort als Markdown kopieren")
        self.copy_btn.clicked.connect(self._copy)
        foot.addWidget(self.copy_btn)
        foot.addStretch()
        self.foot = QWidget()
        self.foot.setLayout(foot)
        self.foot.hide()
        lay.addWidget(self.foot)

        self._render_timer = QTimer(self, singleShot=True, interval=60)
        self._render_timer.timeout.connect(self._render)
        self.spinner.start()

    def append(self, chunk: str) -> None:
        self.text += chunk
        if not self._render_timer.isActive():
            self._render_timer.start()

    def _render(self) -> None:
        if not self.text.strip():
            return
        self.body.setText(f"<style>{CSS}</style>{to_html(self.text)}")
        self.body.show()
        self.think_row.hide()

    def note(self, text: str, tool_id: str | None = None) -> None:
        """Arbeitsschritt anzeigen bzw. aktualisieren (z. B. „Datei lesen ✓“)."""
        if tool_id and tool_id in self._tools:
            self._tools[tool_id].setText(text)
            return
        line = label(text, "ChatActivity", wrap=True)
        self.activity.addWidget(line)
        if tool_id:
            self._tools[tool_id] = line

    def tool(self, ev: ToolCall) -> None:
        title = ev.title or self._titles.get(ev.tool_call_id) or "Werkzeug"
        self._titles[ev.tool_call_id] = title
        if "lessons_capture" in title.lower():
            if ev.status == "completed":
                self.note("💡  Lesson-Entwurf erfasst – zu prüfen unter „Lessons Learned“", ev.tool_call_id)
            return
        mark = TOOL_DONE.get(ev.status, "…")
        self.note(f"⚙  {title}  {mark}", ev.tool_call_id)

    def finish(self, error: str = "", cancelled: bool = False) -> None:
        self._render_timer.stop()
        self._render()
        self.spinner.stop()
        self.think_row.hide()
        if cancelled:
            self.note("⏹  Abgebrochen")
        if error:
            self.error.show_message("error", error)
        self.foot.setVisible(bool(self.text.strip()))

    def _copy(self) -> None:
        QGuiApplication.clipboard().setText(self.text.strip())
        self.copy_btn.setText("✓  Kopiert")
        QTimer.singleShot(1500, lambda: self.copy_btn.setText("⧉  Kopieren"))


# ---------------------------------------------------------------------------
# Eingabe


class _ComposerKeys(QObject):
    """Enter sendet, Umschalt+Enter fügt eine Zeile ein."""

    def __init__(self, send):
        super().__init__()
        self.send = send

    def eventFilter(self, obj, event):
        if event.type() == QEvent.KeyPress and event.key() in (Qt.Key_Return, Qt.Key_Enter) \
                and not event.modifiers() & Qt.ShiftModifier:
            self.send()
            return True
        return False


class Composer(QFrame):
    """Eingabefeld mit Anhängen, „+“ und Senden/Stopp-Knopf."""

    send_requested = Signal()
    stop_requested = Signal()

    def __init__(self):
        super().__init__()
        self.setObjectName("Composer")
        self.files: list[str] = []
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 10, 10, 10)
        lay.setSpacing(6)
        self.chips_host = QWidget()
        self.chips = QHBoxLayout(self.chips_host)
        self.chips.setContentsMargins(0, 0, 0, 0)
        self.chips.setSpacing(6)
        self.chips_host.hide()
        lay.addWidget(self.chips_host)

        self.input = QPlainTextEdit()
        self.input.setObjectName("ComposerInput")
        self.input.setPlaceholderText("Schreib eine Nachricht …")
        self.input.setTabChangesFocus(True)
        self.input.textChanged.connect(self._grow)
        self._keys = _ComposerKeys(self.send_requested.emit)
        self.input.installEventFilter(self._keys)
        lay.addWidget(self.input)

        row = QHBoxLayout()
        row.setSpacing(6)
        self.attach_btn = QToolButton()
        self.attach_btn.setObjectName("ComposerAttach")
        self.attach_btn.setText("+")
        self.attach_btn.setToolTip("Dateien anhängen")
        self.attach_btn.setCursor(Qt.PointingHandCursor)
        self.attach_btn.clicked.connect(self._pick)
        row.addWidget(self.attach_btn)
        row.addStretch()
        self.send_btn = QToolButton()
        self.send_btn.setObjectName("ComposerSend")
        self.send_btn.setCursor(Qt.PointingHandCursor)
        self.send_btn.clicked.connect(self._on_send_btn)
        row.addWidget(self.send_btn)
        lay.addLayout(row)
        self.set_busy(False)
        self._grow()

    # ---- Anhänge -----------------------------------------------------------
    def _pick(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(self, "Dateien anhängen")
        self.add_files(paths)

    def add_files(self, paths: list[str]) -> None:
        for p in paths:
            if Path(p).is_file() and p not in self.files:
                self.files.append(p)
        self._show_chips()

    def _remove(self, path: str) -> None:
        if path in self.files:
            self.files.remove(path)
        self._show_chips()

    def _show_chips(self) -> None:
        clear_layout(self.chips)
        for p in self.files:
            chip = QFrame()
            chip.setObjectName("ComposerChip")
            cl = QHBoxLayout(chip)
            cl.setContentsMargins(10, 4, 4, 4)
            cl.setSpacing(4)
            name = label(f"📎  {Path(p).name}")
            name.setToolTip(p)
            cl.addWidget(name)
            rm = QToolButton()
            rm.setObjectName("ChipRemove")
            rm.setText("✕")
            rm.setToolTip("Entfernen")
            rm.clicked.connect(lambda _=False, path=p: self._remove(path))
            cl.addWidget(rm)
            self.chips.addWidget(chip)
        self.chips.addStretch()
        self.chips_host.setVisible(bool(self.files))
        self._update_send()

    def take(self) -> tuple[str, list[str]]:
        text, files = self.input.toPlainText().strip(), list(self.files)
        self.input.clear()
        self.files.clear()
        self._show_chips()
        return text, files

    # ---- Darstellung ---------------------------------------------------------
    def _grow(self) -> None:
        """Eingabefeld wächst mit dem Text (1 bis 8 Zeilen)."""
        lines = max(1, min(8, int(self.input.document().size().height())))  # QPlainTextEdit: Höhe in Zeilen
        margin = self.input.document().documentMargin() * 2 + 6
        self.input.setFixedHeight(int(lines * self.input.fontMetrics().lineSpacing() + margin))
        self._update_send()

    def set_busy(self, busy: bool) -> None:
        self.busy = busy
        self.send_btn.setText("■" if busy else "↑")
        self.send_btn.setToolTip("Antwort abbrechen" if busy else "Senden (Enter)")
        set_prop(self.send_btn, "busy", busy)
        self._update_send()

    def _update_send(self) -> None:
        has = bool(self.input.toPlainText().strip() or self.files)
        self.send_btn.setEnabled(self.busy or has)

    def _on_send_btn(self) -> None:
        (self.stop_requested if self.busy else self.send_requested).emit()


# ---------------------------------------------------------------------------
# Verlauf


class ChatHistoryPanel(QFrame):
    """Frühere Chats (neueste zuerst): öffnen, durchsuchen, löschen."""

    open_requested = Signal(object)  # Path
    delete_requested = Signal(object)  # Path
    new_requested = Signal()

    def __init__(self):
        super().__init__()
        self.setObjectName("ChatHistory")
        self.setFixedWidth(260)
        self.current: Path | None = None
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 6, 12, 18)
        lay.setSpacing(8)
        head = QHBoxLayout()
        head.addWidget(label("Verlauf", "H3"), 1)
        new = button("✎", "ghost", "Neuer Chat")
        new.setFixedWidth(36)
        new.clicked.connect(self.new_requested)
        head.addWidget(new)
        lay.addLayout(head)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Chats durchsuchen …")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(lambda _: self.refresh())
        lay.addWidget(self.search)
        self.list = QListWidget()
        self.list.setObjectName("ChatList")
        self.list.setWordWrap(True)
        self.list.itemClicked.connect(self._open)
        self.list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.list.customContextMenuRequested.connect(self._menu)
        lay.addWidget(self.list, 1)
        self.empty = label("Noch keine früheren Chats.", "Faint", wrap=True)
        lay.addWidget(self.empty)
        self.delete_btn = button("Chat löschen", "ghost")
        self.delete_btn.clicked.connect(self._delete_selected)
        lay.addWidget(self.delete_btn, 0, Qt.AlignLeft)

    def refresh(self, current: Path | None = ...) -> None:
        if current is not ...:
            self.current = current
        query = self.search.text().strip().lower()
        self.list.clear()
        chats = list_chats(chats_dir())
        for chat in chats:
            if query and query not in chat.title.lower() and not _contains(chat.root, query):
                continue
            item = QListWidgetItem(f"{chat.title}\n{chat.when}")
            item.setData(Qt.UserRole, str(chat.root))
            item.setToolTip(f"{chat.title}\n{chat.count} Nachrichten · {chat.when}")
            self.list.addItem(item)
            if self.current is not None and chat.root == self.current:
                item.setSelected(True)
                self.list.setCurrentItem(item)
        self.empty.setVisible(self.list.count() == 0)
        self.empty.setText("Keine Treffer." if query and chats else "Noch keine früheren Chats.")
        self.delete_btn.setVisible(self.list.count() > 0)

    def _open(self, item: QListWidgetItem) -> None:
        self.open_requested.emit(Path(item.data(Qt.UserRole)))

    def _delete_selected(self) -> None:
        if item := self.list.currentItem():
            self.delete_requested.emit(Path(item.data(Qt.UserRole)))

    def _menu(self, pos) -> None:
        from PySide6.QtWidgets import QMenu

        item = self.list.itemAt(pos)
        if item is None:
            return
        menu = QMenu(self)
        menu.addAction("Öffnen", lambda: self._open(item))
        menu.addAction("Löschen …", lambda: self.delete_requested.emit(Path(item.data(Qt.UserRole))))
        menu.exec(self.list.mapToGlobal(pos))


def _contains(root: Path, query: str) -> bool:
    try:
        return query in (root / "chat.json").read_text(encoding="utf-8").lower()
    except OSError:
        return False


# ---------------------------------------------------------------------------
# Seite


class ChatPage(QWidget):
    open_settings = Signal()

    def __init__(self, settings: Settings, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("Page")
        self.setAcceptDrops(True)
        self.settings = settings
        self.session: AgentSession | None = None
        self.ws: ChatWorkspace | None = None
        self.current: AssistantMessage | None = None
        self._pending: str | None = None  # Nachricht, die auf den Verbindungsaufbau wartet
        self._resume = False  # wiedergeöffneter Chat: nächste Nachricht bringt den Verlauf mit
        self._history_user_choice: bool | None = None  # Verlauf ein-/ausgeblendet (vom Nutzer gewählt)
        self._unsubscribe = None
        self.bridge = AgentBridge()
        self.bridge.event.connect(self._on_event)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        top = QHBoxLayout()
        top.setContentsMargins(40, 30, 40, 10)
        self.history_btn = button("☰", "ghost", "Verlauf ein-/ausblenden")
        self.history_btn.setCheckable(True)
        self.history_btn.setFixedWidth(40)
        self.history_btn.clicked.connect(self._toggle_history)
        top.addWidget(self.history_btn, 0, Qt.AlignVCenter)
        top.addWidget(label("Chat", "H1"))
        self.chat_title = ElideLabel("", "Faint")
        top.addWidget(self.chat_title, 1, Qt.AlignVCenter)
        self.status = label("", "ChatStatus")  # Status hat Vorrang, gekürzt wird der Titel
        top.addWidget(self.status, 0, Qt.AlignVCenter)
        self.login_btn = button("Anmelden …")
        self.login_btn.clicked.connect(self._login)
        self.login_btn.hide()
        top.addWidget(self.login_btn, 0, Qt.AlignVCenter)
        self.reconnect_btn = button("↻  Neu verbinden", "ghost")
        self.reconnect_btn.clicked.connect(self._reconnect)
        self.reconnect_btn.hide()
        top.addWidget(self.reconnect_btn, 0, Qt.AlignVCenter)
        new = button("✎  Neuer Chat", "ghost")
        new.clicked.connect(self.new_chat)
        top.addWidget(new, 0, Qt.AlignVCenter)
        root.addLayout(top)

        self.stack = QStackedWidget()
        root.addWidget(self.stack, 1)

        # ---- Unterhaltung ------------------------------------------------------
        conv = QWidget()
        cl = QVBoxLayout(conv)
        cl.setContentsMargins(0, 0, 0, 0)
        cl.setSpacing(0)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        holder = QWidget()
        hl = QVBoxLayout(holder)
        hl.setContentsMargins(0, 10, 0, 20)
        column = QWidget()
        self.messages = QVBoxLayout(column)
        self.messages.setContentsMargins(0, 0, 0, 0)
        self.messages.setSpacing(22)
        hl.addWidget(_centered(column))
        hl.addStretch()
        self.scroll.setWidget(holder)
        self.scroll.verticalScrollBar().rangeChanged.connect(self._follow)
        self._stick = True
        self.scroll.verticalScrollBar().valueChanged.connect(self._track_stick)
        cl.addWidget(self.scroll, 1)

        bottom = QWidget()
        bl = QVBoxLayout(bottom)
        bl.setContentsMargins(0, 6, 0, 22)
        bl.setSpacing(8)
        panels = QWidget()
        pl = QVBoxLayout(panels)
        pl.setContentsMargins(0, 0, 0, 0)
        pl.setSpacing(8)
        self.banner = Banner()
        pl.addWidget(self.banner)
        self.permission = PermissionPanel()
        self.question = QuestionPanel()
        pl.addWidget(self.permission)
        pl.addWidget(self.question)
        self.composer = Composer()
        self.composer.send_requested.connect(self.send)
        self.composer.stop_requested.connect(self.cancel)
        pl.addWidget(self.composer)
        bl.addWidget(_centered(panels))
        cl.addWidget(bottom)
        shell = QWidget()  # Verlauf links, Unterhaltung rechts
        sl = QHBoxLayout(shell)
        sl.setContentsMargins(0, 0, 0, 0)
        sl.setSpacing(0)
        self.history = ChatHistoryPanel()
        self.history.open_requested.connect(self.open_chat)
        self.history.delete_requested.connect(self.delete_chat)
        self.history.new_requested.connect(self.new_chat)
        sl.addWidget(self.history)
        sl.addWidget(conv, 1)
        self.stack.addWidget(shell)
        self.conversation = shell

        # ---- Kein Agent eingerichtet -----------------------------------------
        off = QWidget()
        ol = QVBoxLayout(off)
        ol.addStretch(1)
        box = QFrame()
        box.setObjectName("Card")
        bl2 = QVBoxLayout(box)
        bl2.setContentsMargins(30, 28, 30, 28)
        bl2.setSpacing(10)
        icon = label("💬", "H1")
        icon.setStyleSheet("font-size: 36pt;")
        bl2.addWidget(icon, 0, Qt.AlignHCenter)
        t = label("Der Chat braucht einen KI-Agenten", "H2")
        t.setAlignment(Qt.AlignCenter)
        bl2.addWidget(t)
        d = label("Einstellungen → Verbindung zur KI → „KI-Agent über ACP“ (oder Demo-Modus).", "Muted", wrap=True)
        d.setAlignment(Qt.AlignCenter)
        bl2.addWidget(d)
        go = button("⚙️  Zu den Einstellungen", "primary")
        go.clicked.connect(self.open_settings.emit)
        bl2.addWidget(go, 0, Qt.AlignHCenter)
        ol.addWidget(_centered(box))
        ol.addStretch(2)
        self.stack.addWidget(off)
        self.unavailable = off

        self._show_welcome()
        self._update_state()

    # ==================================================================
    # Ansicht
    def _show_welcome(self) -> None:
        clear_layout(self.messages)
        welcome = QWidget()
        wl = QVBoxLayout(welcome)
        wl.setContentsMargins(0, 70, 0, 0)
        wl.setSpacing(18)
        hello = label("✳︎  Wie kann ich helfen?", "ChatHello")
        hello.setAlignment(Qt.AlignCenter)
        wl.addWidget(hello)
        chips = QWidget()
        row = FlowLayout(chips, spacing=8, centered=True)  # bricht bei schmalem Fenster um
        for text in SUGGESTIONS:
            b = button(text, "suggestion")
            b.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
            b.clicked.connect(lambda _=False, t=text: self._suggest(t))
            row.addWidget(b)
        wl.addWidget(chips)
        self.welcome = welcome
        self.messages.addWidget(welcome)

    # ---- Verlauf ----------------------------------------------------------------
    def _toggle_history(self) -> None:
        self._history_user_choice = self.history_btn.isChecked()
        self._show_history(self._history_user_choice)

    def _show_history(self, on: bool) -> None:
        self.history.setVisible(on)
        self.history_btn.setChecked(on)
        if on:
            self.history.refresh(self.ws.root if self.ws else None)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        # Ohne Wahl des Nutzers: Verlauf nur bei breitem Fenster zeigen
        if self._history_user_choice is None:
            self._show_history(self.width() >= 1000)

    def open_chat(self, root: Path) -> None:
        """Früheren Chat öffnen: Verlauf anzeigen, weiterschreiben mit neuer Agent-Sitzung."""
        if self.ws is not None and self.ws.root == root:
            return
        if self.busy and QMessageBox.question(
                self, "Chat wechseln", "Der Agent antwortet gerade. Abbrechen und den Chat wechseln?") \
                != QMessageBox.Yes:
            return
        self.permission.cancel_all()
        self.question.cancel_all()
        self._drop_session()
        self.current = None
        self._pending = None
        self.ws = ChatWorkspace.load(root)
        self._resume = bool(self.ws.messages)
        clear_layout(self.messages)
        self.welcome = None
        for m in self.ws.messages:
            if m.get("role") == "du":
                self.messages.addWidget(UserMessage(str(m.get("text") or ""), list(m.get("attachments") or [])))
            else:
                reply = AssistantMessage()
                reply.append(str(m.get("text") or ""))
                reply.finish()
                self.messages.addWidget(reply)
        self._stick = True
        self.banner.show_message("info", "")
        self.chat_title.setText(f"·  {self.ws.title}")
        self.history.refresh(root)
        self._update_state()
        if agent_available(self.settings):
            self._ensure_session()
        QTimer.singleShot(0, self.composer.input.setFocus)

    def delete_chat(self, root: Path) -> None:
        if QMessageBox.question(self, "Chat löschen",
                                "Diesen Chat mit Verlauf und Anhängen endgültig löschen?") != QMessageBox.Yes:
            return
        if self.ws is not None and self.ws.root == root:
            if self.busy:
                QMessageBox.information(self, "Chat löschen", "Der Agent antwortet gerade. Bitte zuerst abbrechen.")
                return
            self._drop_session()
            self.ws = None
            self._reset_view()
        try:
            delete_chat(root, chats_dir())
        except (OSError, ValueError) as exc:
            self.banner.show_message("error", f"Chat konnte nicht gelöscht werden: {exc}")
        self.history.refresh(self.ws.root if self.ws else None)

    def _save_history(self) -> None:
        if self.ws:
            try:
                self.ws.save_history()
            except OSError:
                pass
            if self.history.isVisible():
                self.history.refresh(self.ws.root)
            self.chat_title.setText(f"·  {self.ws.title}" if self.ws.messages else "")

    def _suggest(self, text: str) -> None:
        self.composer.input.setPlainText(text)
        self.send()

    def _add(self, widget: QWidget) -> None:
        if self.welcome is not None:
            self.welcome.setParent(None)
            self.welcome.deleteLater()
            self.welcome = None
        self._stick = True
        self.messages.addWidget(widget)

    def _track_stick(self, value: int) -> None:
        bar = self.scroll.verticalScrollBar()
        self._stick = value >= bar.maximum() - 40

    def _follow(self, _min: int, maximum: int) -> None:
        if self._stick:
            self.scroll.verticalScrollBar().setValue(maximum)

    def _set_status(self, text: str, state: str) -> None:
        self.status.setText(f"●  {text}" if text else "")
        set_prop(self.status, "state", state)

    def _update_state(self) -> None:
        available = agent_available(self.settings)
        self.stack.setCurrentWidget(self.conversation if available else self.unavailable)
        busy = bool(self.session and self.session.busy)
        self.composer.set_busy(busy)

    def showEvent(self, event):
        super().showEvent(event)
        self._update_state()
        if agent_available(self.settings):
            self._ensure_session()  # schon beim Öffnen verbinden, dann antwortet der Agent schneller
            QTimer.singleShot(0, self.composer.input.setFocus)

    # ---- Drag & Drop -----------------------------------------------------------
    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event):
        paths = [u.toLocalFile() for u in event.mimeData().urls() if u.isLocalFile()]
        self.composer.add_files(paths)
        event.acceptProposedAction()

    # ==================================================================
    # Sitzung
    def _ensure_session(self) -> AgentSession | None:
        if self.session is not None and not self.session.closed and not self.session.error:
            return self.session
        try:
            if self.ws is None:
                self.ws = ChatWorkspace.create(chats_dir())
                for problem in self.ws.provision(lessons_provision.active(self.settings)):
                    self.banner.show_message("warning", problem)
            session = create_session(self.settings, self.ws.root,
                                     {"project": "Chat", "session": f"chat/{self.ws.root.name}"})
        except (AgentSetupError, OSError) as exc:
            self.banner.show_message("error", str(exc))
            self._set_status("Nicht verbunden", "error")
            self.reconnect_btn.show()
            return None
        self._drop_session()
        self.session = session
        self._unsubscribe = session.subscribe(self.bridge.event.emit)
        self.reconnect_btn.hide()
        self.login_btn.hide()
        self._set_status("Verbinde …", "connecting")
        session.start()
        return session

    def _drop_session(self) -> None:
        if self._unsubscribe:
            self._unsubscribe()
            self._unsubscribe = None
        if self.session is not None:
            self.session.close()
        self.session = None

    def send(self) -> None:
        if self.composer.busy:
            return
        text, files = self.composer.take()
        if not text and not files:
            return
        session = self._ensure_session()
        if session is None or self.ws is None:
            return
        try:
            rel = self.ws.add_attachments(files)
        except OSError as exc:
            self.banner.show_message("error", f"Anhang konnte nicht übernommen werden: {exc}")
            return
        self.banner.show_message("info", "")
        self._add(UserMessage(text, rel))
        prompt = compose_prompt(text, rel)
        if self._resume:  # wiedergeöffneter Chat: neue Sitzung kennt den bisherigen Verlauf noch nicht
            prompt = resume_prompt(self.ws.messages, prompt)
            self._resume = False
        self.ws.add_message("du", text, rel)
        self._save_history()
        self.composer.set_busy(True)
        if session.ready:
            self._prompt(prompt)
        else:
            self._pending = prompt  # wird nach „Verbunden“ gesendet
            self._start_reply()

    def _prompt(self, prompt: str) -> None:
        try:
            self.session.prompt(prompt)
        except RuntimeError as exc:
            self._start_reply().finish(str(exc))
            self.composer.set_busy(False)

    def _start_reply(self) -> AssistantMessage:
        if self.current is None:
            self.current = AssistantMessage()
            self._add(self.current)
        return self.current

    def cancel(self) -> None:
        self.permission.cancel_all()
        self.question.cancel_all()
        if self._pending is not None:
            self._pending = None
            if self.current:
                self.current.finish(cancelled=True)
                self.current = None
            self.composer.set_busy(False)
            return
        if self.session:
            self.session.cancel()

    def new_chat(self) -> None:
        if self.session and self.session.busy and QMessageBox.question(
                self, "Neuer Chat", "Der Agent antwortet gerade. Abbrechen und neu beginnen?") != QMessageBox.Yes:
            return
        self.permission.cancel_all()
        self.question.cancel_all()
        self._drop_session()
        self.ws = None
        self._reset_view()
        if self.history.isVisible():
            self.history.refresh(None)
        if agent_available(self.settings) and self.isVisible():
            self._ensure_session()

    def _reset_view(self) -> None:
        self.current = None
        self._pending = None
        self._resume = False
        self.chat_title.setText("")
        self.banner.show_message("info", "")
        self._show_welcome()
        self._update_state()

    def settings_changed(self) -> None:
        """Einstellungen gespeichert: Beim nächsten Senden mit der neuen Konfiguration verbinden."""
        if self.session and self.session.busy:
            return
        self._drop_session()
        self._set_status("", "idle")
        self._update_state()

    def shutdown(self) -> None:
        self._drop_session()

    @property
    def busy(self) -> bool:
        return bool(self.session and self.session.busy)

    def _reconnect(self) -> None:
        self._drop_session()
        self.banner.show_message("info", "")
        self._ensure_session()

    def _login(self) -> None:
        if not open_in_terminal(login_command(self.settings)):
            QMessageBox.information(self, "Anmelden", " ".join(login_command(self.settings)))

    # ==================================================================
    # Ereignisse (UI-Thread)
    def _on_event(self, ev: AgentEvent) -> None:
        if self.session is None:
            return
        if isinstance(ev, Status):
            self._set_status("Verbinde …", "connecting")
        elif isinstance(ev, Connected):
            self._set_status(f"{ev.agent_name}".strip() or "Verbunden", "ready")
            if self._pending is not None:
                prompt, self._pending = self._pending, None
                self._prompt(prompt)
        elif isinstance(ev, TurnStarted):
            self._start_reply()
            self._set_status(self.status.text().removeprefix("●  "), "busy")
            self.composer.set_busy(True)
        elif isinstance(ev, TextChunk):
            if ev.role == "agent":
                self._start_reply().append(ev.text)
        elif isinstance(ev, ToolCall):
            self._start_reply().tool(ev)
        elif isinstance(ev, PermissionRequest):
            self.permission.add(ev)
        elif isinstance(ev, QuestionRequest):
            self.question.add(ev)
        elif isinstance(ev, QuestionAnswered):
            self._start_reply().note(f"↳  {ev.summary}")
        elif isinstance(ev, TurnEnded):
            self._end_turn(cancelled=ev.stop_reason == "cancelled")
        elif isinstance(ev, TurnFailed):
            self._end_turn(error=ev.message)
        elif isinstance(ev, Failed):
            if self.current or self._pending is not None:
                self._pending = None
                self._end_turn(error=ev.message)
            else:
                self.banner.show_message("error", ev.message)
            self._set_status("Nicht verbunden", "error")
            self.reconnect_btn.show()
            self.login_btn.setVisible(ev.login_required)
        elif isinstance(ev, Closed):
            if self.current:
                self._end_turn()
            if self.status.property("state") != "error":
                self._set_status("Sitzung beendet", "idle")
        self.composer.set_busy(bool(self.session and self.session.busy) or self._pending is not None)

    def _end_turn(self, error: str = "", cancelled: bool = False) -> None:
        self.permission.cancel_all()
        self.question.cancel_all()
        if self.current:
            self.current.finish(error, cancelled)
            if self.ws and self.current.text.strip():
                self.ws.add_message("agent", self.current.text.strip())
            self.current = None
        if self.session and self.session.connected:
            self._set_status(self.status.text().removeprefix("●  "), "ready")
        self._save_history()
