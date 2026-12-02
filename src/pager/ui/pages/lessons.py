"""Lessons Learned: Bibliothek, Posteingang für Entwürfe und Editor.

Die Bibliothek zeigt, was der Agent früher falsch verstanden hat und wie es richtig ist. Entwürfe,
die der Agent im Chat gemeldet hat (MCP-Werkzeug ``lessons_capture``), landen im Posteingang und
werden erst nach dem Bestätigen hier wieder an den Agenten geliefert.
"""

from __future__ import annotations

import dataclasses
import datetime as dt
import html
import sqlite3
from collections.abc import Callable
from typing import Any

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import (
    QBoxLayout, QButtonGroup, QComboBox, QFormLayout, QFrame, QGridLayout, QHBoxLayout, QInputDialog, QLabel, QLineEdit,
    QMenu, QMessageBox,
    QPlainTextEdit, QScrollArea, QSizePolicy, QStackedWidget, QVBoxLayout, QWidget,
)

from pager.lessons import SORTS, Lesson, LessonError, LessonStore
from pager.ui.theme import C
from pager.ui.widgets.common import Banner, Card, button, clear_layout, label, with_help

VIEWS = {
    "library": ("Bibliothek", ("bestaetigt",)),
    "inbox": ("Posteingang", ("entwurf", "bestaetigt")),  # bestätigte nur, wenn erneut aufgetreten
    "archive": ("Archiv", ("verworfen", "veraltet")),
}
LANGUAGES = ["", "python", "scl", "xml", "json", "yaml", "javascript", "typescript", "csharp", "sql", "text"]


def _when(stamp: str | None) -> str:
    try:
        return dt.datetime.fromisoformat(stamp or "").strftime("%d.%m.%Y %H:%M")
    except ValueError:
        return ""


def _esc(text: str | None) -> str:
    return html.escape(text or "").replace("\n", "<br>")


# ---------------------------------------------------------------------------
# Karte einer Lesson (Bibliothek und Live-Vorschau im Editor)


class ElidedLabel(QLabel):
    """Einzeilige Beschriftung, die bei Platzmangel mit „…“ endet (voller Text als Tooltip)."""

    def __init__(self, text: str, name: str | None = None):
        super().__init__()
        self.full = text
        if name:
            self.setObjectName(name)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.setMinimumWidth(40)
        self.setText(text)  # für die Höhe (sizeHint)

    def paintEvent(self, _event):
        painter = QPainter(self)
        rect = self.contentsRect()
        shown = self.fontMetrics().elidedText(self.full, Qt.ElideRight, rect.width())
        self.setToolTip(self.full if shown != self.full else "")
        self.style().drawItemText(painter, rect, Qt.AlignLeft | Qt.AlignVCenter, self.palette(), self.isEnabled(),
                                  shown, self.foregroundRole())


class _Head(QFrame):
    clicked = Signal()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)


class LessonCard(QFrame):
    """Eine Lesson. In Listen zusammengeklappt (nur der Titel als Regel), ein Klick zeigt die Details.

    ``collapsible=False`` (Vorschau im Editor) zeigt immer alles."""

    action = Signal(str, str)  # (aktion, lesson_id)
    toggled = Signal(str, bool)  # (lesson_id, aufgeklappt)

    def __init__(self, lesson: Lesson, interactive: bool = True, collapsible: bool = True, expanded: bool = False,
                 parent: QWidget | None = None):
        super().__init__(parent)
        self.lesson = lesson
        recurred = bool(lesson.recurred_at and lesson.status == "bestaetigt")
        self.setObjectName("LessonCard")
        self.setProperty("status", lesson.status)
        self.setProperty("recurred", recurred)
        self.setProperty("collapsible", collapsible)
        lay = QVBoxLayout(self)
        lay.setSpacing(0)

        status = label(lesson.status_label, "LessonStatus")
        status.setProperty("status", lesson.status)

        if collapsible:
            lay.setContentsMargins(16, 13, 16, 13)
            head = _Head()
            head.setObjectName("LessonHead")
            head.setCursor(Qt.PointingHandCursor)
            head.clicked.connect(self.toggle)
            grid = QGridLayout(head)
            grid.setContentsMargins(0, 0, 0, 0)
            grid.setHorizontalSpacing(8)
            grid.setVerticalSpacing(2)
            self.chevron = label("", "Chevron")
            self.chevron.setFixedWidth(14)
            grid.addWidget(self.chevron, 0, 0, Qt.AlignVCenter)
            grid.addWidget(ElidedLabel(lesson.title or "Titel der Lesson", "LessonTitle"), 0, 1)
            badges = QHBoxLayout()
            badges.setSpacing(6)
            if recurred:
                badges.addWidget(label("⚠ erneut aufgetreten", "LessonRecurred"))
            if lesson.status != "bestaetigt":
                badges.addWidget(status)
            grid.addLayout(badges, 0, 2, Qt.AlignRight | Qt.AlignVCenter)
            grid.setColumnStretch(1, 1)
            lay.addWidget(head)
        else:
            lay.setContentsMargins(20, 16, 20, 16)
            head = QHBoxLayout()
            head.setSpacing(10)
            title = label(lesson.title or "Titel der Lesson", "H3", wrap=True)
            title.setTextInteractionFlags(Qt.TextSelectableByMouse)
            head.addWidget(title, 1)
            head.addWidget(status, 0, Qt.AlignTop)
            lay.addLayout(head)

        self.details = QWidget()
        d = QVBoxLayout(self.details)
        d.setContentsMargins(22 if collapsible else 0, 12 if collapsible else 9, 0, 0)
        d.setSpacing(9)
        self._fill_details(d, lesson, recurred, interactive)
        lay.addWidget(self.details)
        self.collapsible = collapsible
        self._set_expanded(expanded or not collapsible)

    @property
    def expanded(self) -> bool:
        return not self.details.isHidden()

    def toggle(self) -> None:
        self._set_expanded(not self.expanded)
        self.toggled.emit(self.lesson.id, self.expanded)

    def _set_expanded(self, on: bool) -> None:
        self.details.setVisible(on)
        if self.collapsible:
            self.chevron.setText("▾" if on else "▸")

    def _fill_details(self, lay: QVBoxLayout, lesson: Lesson, recurred: bool, interactive: bool) -> None:
        scope = self._scope_text(lesson)
        if scope:
            lay.addWidget(label(scope, "LessonScope", wrap=True))

        if recurred:
            lay.addWidget(Banner("warning", f"Der Fehler ist am {_when(lesson.recurred_at)} trotz dieser Lesson erneut "
                                            "aufgetreten – sie greift beim Abruf offenbar nicht. Titel, Wortwahl oder "
                                            "Scope prüfen."))

        rule = []
        if lesson.situation:
            rule.append(f"<b>Wenn</b> {_esc(lesson.situation)}")
        rule.append(f"<span style='color:{C['success']}; font-weight:600'>✓ Richtig:</span> "
                    f"{_esc(lesson.correct) or '<i>…</i>'}")
        rule.append(f"<span style='color:{C['danger']}; font-weight:600'>✕ Nicht:</span> "
                    f"{_esc(lesson.wrong) or '<i>…</i>'}")
        if lesson.reason:
            rule.append(f"<b>Weil</b> {_esc(lesson.reason)}")
        else:
            rule.append(f"<span style='color:{C['warning']}'>Begründung fehlt</span>")
        body = label("<br>".join(rule), wrap=True, rich=True)
        body.setTextInteractionFlags(Qt.TextSelectableByMouse)
        lay.addWidget(body)

        if lesson.example_before or lesson.example_after:
            row = QHBoxLayout()
            row.setSpacing(8)
            lang = f" · {lesson.example_lang}" if lesson.example_lang else ""
            for name, text, head_text in (("DiffOld", lesson.example_before, f"VORHER (FALSCH){lang}"),
                                          ("DiffNew", lesson.example_after, f"NACHHER (RICHTIG){lang}")):
                box = QFrame()
                box.setObjectName(name)
                b = QVBoxLayout(box)
                b.setContentsMargins(10, 8, 10, 8)
                b.setSpacing(4)
                b.addWidget(label(head_text, "DiffHead"))
                code = label(text or "—", "Code", wrap=True)
                code.setTextInteractionFlags(Qt.TextSelectableByMouse)
                b.addWidget(code)
                box.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
                row.addWidget(box, 1)
            lay.addLayout(row)

        foot = QHBoxLayout()
        foot.setSpacing(6)
        meta = [f"{lesson.occurrence_count}× aufgetreten", f"{lesson.applied_count}× angewendet", lesson.source_label]
        if lesson.confidence is not None and lesson.source != "manuell":
            meta.append(f"Konfidenz {round(lesson.confidence * 100)} %")
        if when := _when(lesson.updated_at):
            meta.append(when)
        foot.addWidget(label(" · ".join(meta), "Faint", wrap=True), 1)
        if interactive:
            self._buttons(foot)
        lay.addLayout(foot)

    @staticmethod
    def _scope_text(lesson: Lesson) -> str:
        parts = []
        for prefix, value in (("Projekt", lesson.scope_project), ("Modul", lesson.scope_module),
                              ("Werkzeug", lesson.scope_tool)):
            if value:
                parts.append(f"{prefix}: {value}")
        if lesson.scope_filetypes:
            parts.append(", ".join(lesson.scope_filetypes))
        parts += [f"#{t}" for t in lesson.tags]
        return "  ·  ".join(parts)

    def _buttons(self, row: QHBoxLayout) -> None:
        lesson = self.lesson
        emit = lambda name: (lambda: self.action.emit(name, lesson.id))  # noqa: E731
        if lesson.status == "entwurf":
            reject = button("Verwerfen", "danger")
            reject.clicked.connect(emit("reject"))
            edit = button("Bearbeiten")
            edit.clicked.connect(emit("edit"))
            confirm = button("Bestätigen", "primary", "Ab jetzt liefert PAGER diese Lesson an den Agenten")
            confirm.clicked.connect(emit("confirm"))
            for b in (reject, edit, confirm):
                row.addWidget(b)
        elif lesson.status == "bestaetigt":
            edit = button("Bearbeiten")
            edit.clicked.connect(emit("edit"))
            row.addWidget(edit)
        else:
            restore = button("Wiederherstellen")
            restore.clicked.connect(emit("restore"))
            row.addWidget(restore)

        more = button("⋯", "ghost", "Weitere Aktionen")
        more.setObjectName("MenuButton")
        menu = QMenu(more)
        if lesson.status == "entwurf":
            menu.addAction("Mit vorhandener Lesson zusammenführen …", emit("merge"))
        if lesson.status == "bestaetigt":
            if lesson.recurred_at:
                menu.addAction("Hinweis „erneut aufgetreten“ ausblenden", emit("acknowledge"))
            menu.addAction("Als veraltet markieren", emit("obsolete"))
        menu.addAction("Gesprächsausschnitt anzeigen", emit("source"))
        menu.addSeparator()
        menu.addAction("Löschen …", emit("delete"))
        more.setMenu(menu)
        row.addWidget(more)


# ---------------------------------------------------------------------------
# Editor


def _plain(height: int, placeholder: str, code: bool = False) -> QPlainTextEdit:
    edit = QPlainTextEdit()
    edit.setPlaceholderText(placeholder)
    edit.setFixedHeight(height)
    edit.setTabChangesFocus(not code)
    if code:
        edit.setObjectName("CodeEdit")
        edit.setLineWrapMode(QPlainTextEdit.NoWrap)
    return edit


def _combo(placeholder: str) -> QComboBox:
    box = QComboBox()
    box.setEditable(True)
    box.setInsertPolicy(QComboBox.NoInsert)
    box.lineEdit().setPlaceholderText(placeholder)
    return box


class LessonEditor(QWidget):
    """Geführtes Formular nach dem Muster *Wenn → dann richtig → nicht falsch → weil* mit Live-Vorschau."""

    saved = Signal(str)  # lesson_id
    back = Signal()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.cols.setDirection(QBoxLayout.LeftToRight if self.width() >= 900 else QBoxLayout.TopToBottom)

    def __init__(self, store_getter: Callable[[], LessonStore], parent: QWidget | None = None):
        super().__init__(parent)
        self.store_getter = store_getter
        self.lesson: Lesson | None = None
        self._snapshot: dict[str, Any] = {}

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(14)

        head = QHBoxLayout()
        back = button("←  Zur Bibliothek", "ghost")
        back.clicked.connect(self.back.emit)
        head.addWidget(back, 0, Qt.AlignLeft)
        head.addStretch()
        root.addLayout(head)
        titles = QVBoxLayout()
        titles.setSpacing(4)
        self.heading = label("Neue Lesson", "H1")
        self.subheading = label("", "Muted", wrap=True)
        titles.addWidget(self.heading)
        titles.addWidget(self.subheading)
        root.addLayout(titles)

        cols = QBoxLayout(QBoxLayout.LeftToRight)  # schmal: Abruftest unter das Formular
        cols.setSpacing(18)
        self.cols = cols

        # ---- Formular (links) --------------------------------------------
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        holder = QWidget()
        left = QVBoxLayout(holder)
        left.setContentsMargins(0, 0, 6, 0)
        left.setSpacing(14)

        rule = Card(spacing=10)
        rule.body.addWidget(label("Regel", "H2"))
        form = self._form(rule)
        self.title = QLineEdit()
        self.title.setPlaceholderText("Als Regel formulieren, z. B. „Feldbus-Adressen sind hexadezimal“")
        form.addRow("Titel *", self.title)
        self.situation = _plain(58, "Wenn … – in welcher Situation gilt die Regel?")
        form.addRow("Wenn", self.situation)
        self.correct = _plain(58, "… dann ist richtig: (das richtige Verhalten bzw. Wissen)")
        form.addRow("Dann richtig *", self.correct)
        self.wrong = _plain(58, "… nicht: (was der Agent falsch angenommen hat)")
        form.addRow("Nicht *", self.wrong)
        self.reason = _plain(58, "… weil: (leer lassen, wenn keine Begründung bekannt ist – wird als „fehlt“ markiert)")
        form.addRow("Weil", self.reason)
        left.addWidget(rule)

        ex = Card(spacing=10)
        ex_head = QHBoxLayout()
        ex_head.addWidget(label("Beispiel", "H2"))
        ex_head.addStretch()
        ex_head.addWidget(label("Sprache", "Faint"))
        self.example_lang = QComboBox()
        self.example_lang.setEditable(True)
        self.example_lang.addItems(LANGUAGES)
        self.example_lang.setMinimumWidth(130)
        ex_head.addWidget(self.example_lang)
        ex.body.addLayout(ex_head)
        pair = QHBoxLayout()
        self.example_before = _plain(120, "Vorher (falsch)", code=True)
        self.example_after = _plain(120, "Nachher (richtig)", code=True)
        pair.addWidget(self.example_before)
        pair.addWidget(self.example_after)
        ex.body.addLayout(pair)
        left.addWidget(ex)

        sc = Card(spacing=10)
        sc.body.addWidget(with_help(label("Geltungsbereich", "H2"),
                                    "Der Agent bekommt eine Lesson nur, wenn ihr Geltungsbereich zur Aufgabe passt. "
                                    "Leere Felder gelten überall.<br><br>Als Projekt trägt PAGER den Namen des "
                                    "Workflows ein.", "Geltungsbereich"))
        sc.body.addWidget(label("Leer = gilt überall.", "Faint"))
        form = self._form(sc)
        self.scope_project = _combo("z. B. Name des Workflows")
        form.addRow("Projekt", self.scope_project)
        self.scope_module = _combo("z. B. Baustein, Teilanlage")
        form.addRow("Modul", self.scope_module)
        self.scope_tool = _combo("z. B. TIA Portal, Excel")
        form.addRow("Werkzeug", self.scope_tool)
        self.scope_filetypes = QLineEdit()
        self.scope_filetypes.setPlaceholderText("z. B. *.scl, *.xml")
        form.addRow("Dateitypen", self.scope_filetypes)
        self.tags = QLineEdit()
        self.tags.setPlaceholderText("Stichworte, durch Komma getrennt")
        form.addRow("Tags", self.tags)
        self.supersedes = QComboBox()
        form.addRow("Ersetzt", self.supersedes)
        left.addWidget(sc)
        left.addStretch()
        scroll.setWidget(holder)
        cols.addWidget(scroll, 3)

        # ---- Vorschau und Abruftest (rechts) ------------------------------
        right = QVBoxLayout()
        right.setSpacing(10)
        right.addWidget(label("Vorschau", "H3"))
        self.preview_box = QVBoxLayout()
        right.addLayout(self.preview_box)
        test = Card(spacing=8)
        test.body.addWidget(with_help(label("Abruftest", "H3"),
                                      "Beschreibe eine Aufgabe, wie der Agent sie suchen würde. PAGER zeigt, ob und "
                                      "auf welchem Rang er diese Lesson fände – auch mit ungespeicherten Änderungen. "
                                      "Der Agent erhält höchstens 5 Treffer.", "Abruftest"))
        test.body.addWidget(label("Fände der Agent diese Lesson?", "Faint", wrap=True))
        row = QHBoxLayout()
        self.test_query = QLineEdit()
        self.test_query.setPlaceholderText("z. B. Adresse eines Profinet-Teilnehmers eintragen")
        self.test_query.returnPressed.connect(self._run_test)
        test_btn = button("Testen")
        test_btn.clicked.connect(self._run_test)
        row.addWidget(self.test_query, 1)
        row.addWidget(test_btn)
        test.body.addLayout(row)
        self.test_result = label("", "Muted", wrap=True, rich=True)
        test.body.addWidget(self.test_result)
        right.addWidget(test)
        right.addStretch()
        right_w = QWidget()
        right_w.setLayout(right)
        right_w.setMinimumWidth(360)
        cols.addWidget(right_w, 2)
        root.addLayout(cols, 1)

        foot = QHBoxLayout()
        self.banner = Banner()
        foot.addWidget(self.banner, 1)
        foot.addStretch(0)  # füllt die Zeile, solange keine Meldung sichtbar ist
        self.cancel_btn = button("Abbrechen", "ghost")
        self.cancel_btn.clicked.connect(self.back.emit)
        self.save_btn = button("Speichern")
        self.save_btn.clicked.connect(lambda: self._save(confirm=False))
        self.confirm_btn = button("Speichern && bestätigen", "primary")
        self.confirm_btn.clicked.connect(lambda: self._save(confirm=True))
        for b in (self.cancel_btn, self.save_btn, self.confirm_btn):
            b.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
            foot.addWidget(b, 0, Qt.AlignTop | Qt.AlignRight)
        root.addLayout(foot)

        self._preview_timer = QTimer(self, singleShot=True, interval=150)
        self._preview_timer.timeout.connect(self._update_preview)
        for w in (self.title, self.scope_filetypes, self.tags):
            w.textChanged.connect(self._preview_timer.start)
        for w in (self.situation, self.correct, self.wrong, self.reason, self.example_before, self.example_after):
            w.textChanged.connect(self._preview_timer.start)
        for w in (self.scope_project, self.scope_module, self.scope_tool, self.example_lang):
            w.currentTextChanged.connect(self._preview_timer.start)

    @staticmethod
    def _form(card: Card) -> QFormLayout:
        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignRight | Qt.AlignTop)
        form.setHorizontalSpacing(14)
        form.setVerticalSpacing(10)
        form.setFieldGrowthPolicy(QFormLayout.ExpandingFieldsGrow)
        card.body.addLayout(form)
        return form

    @property
    def store(self) -> LessonStore:
        return self.store_getter()

    # ---- Öffnen ----------------------------------------------------------
    def open_new(self, prefill: dict[str, Any] | None = None) -> None:
        self.lesson = None
        self._fill(prefill or {})
        self.heading.setText("Neue Lesson")
        self.subheading.setText("Gilt sofort nach dem Speichern.")
        self.save_btn.hide()
        self.confirm_btn.setText("Speichern")

    def open_lesson(self, lesson: Lesson) -> None:
        self.lesson = lesson
        self._fill(dataclasses.asdict(lesson))
        self.heading.setText("Lesson bearbeiten")
        if lesson.status == "entwurf":
            self.subheading.setText("Entwurf aus dem Chat – prüfen und bestätigen.")
            self.save_btn.show()
            self.save_btn.setText("Als Entwurf speichern")
            self.confirm_btn.setText("Speichern && bestätigen")
        else:
            self.subheading.setText(f"Status: {lesson.status_label} · {lesson.source_label}")
            self.save_btn.hide()
            self.confirm_btn.setText("Speichern")

    def _fill(self, data: dict[str, Any]) -> None:
        try:
            values = self.store.scope_values()
            others = self.store.list("bestaetigt")
        except sqlite3.Error:
            values, others = {}, []
        for box, key in ((self.scope_project, "scope_project"), (self.scope_module, "scope_module"),
                         (self.scope_tool, "scope_tool")):
            box.blockSignals(True)
            box.clear()
            box.addItems([""] + values.get(key, []))
            box.setCurrentText(data.get(key) or "")
            box.blockSignals(False)
        self.tags.setToolTip("Vorhandene Tags: " + (", ".join(values.get("tags", [])) or "noch keine"))
        self.title.setText(data.get("title") or "")
        self.situation.setPlainText(data.get("situation") or "")
        self.correct.setPlainText(data.get("correct") or "")
        self.wrong.setPlainText(data.get("wrong") or "")
        self.reason.setPlainText(data.get("reason") or "")
        self.example_before.setPlainText(data.get("example_before") or "")
        self.example_after.setPlainText(data.get("example_after") or "")
        self.example_lang.setCurrentText(data.get("example_lang") or "")
        self.scope_filetypes.setText(", ".join(data.get("scope_filetypes") or []))
        self.tags.setText(", ".join(data.get("tags") or []))
        self.supersedes.clear()
        self.supersedes.addItem("— keine —", None)
        own = self.lesson.id if self.lesson else None
        for other in others:
            if other.id != own:
                self.supersedes.addItem(other.title, other.id)
        current = data.get("supersedes_id")
        if current and self.supersedes.findData(current) < 0 and (old := self.store.get(current)):
            self.supersedes.addItem(f"{old.title} ({old.status_label})", old.id)
        self.supersedes.setCurrentIndex(max(0, self.supersedes.findData(current)))
        self.banner.show_message("info", "")
        self.test_result.setText("")
        self._snapshot = self.data()
        self._update_preview()
        self.title.setFocus()

    # ---- Daten ------------------------------------------------------------
    def data(self) -> dict[str, Any]:
        text = lambda w: w.toPlainText().strip()  # noqa: E731
        return {
            "title": self.title.text().strip(),
            "situation": text(self.situation),
            "correct": text(self.correct),
            "wrong": text(self.wrong),
            "reason": text(self.reason),
            "example_before": self.example_before.toPlainText().rstrip(),
            "example_after": self.example_after.toPlainText().rstrip(),
            "example_lang": self.example_lang.currentText().strip(),
            "scope_project": self.scope_project.currentText().strip(),
            "scope_module": self.scope_module.currentText().strip(),
            "scope_tool": self.scope_tool.currentText().strip(),
            "scope_filetypes": self.scope_filetypes.text(),
            "tags": [t.strip() for t in self.tags.text().split(",") if t.strip()],
            "supersedes_id": self.supersedes.currentData(),
        }

    @property
    def dirty(self) -> bool:
        return self.data() != self._snapshot

    def _preview_lesson(self) -> Lesson:
        d = self.data()
        base = self.lesson or Lesson(id="neu", title="", wrong="", correct="", status="bestaetigt",
                                     source="manuell", created_at="", updated_at="")
        from pager.lessons.store import _norm_filetypes  # gleiche Schreibweise wie beim Speichern

        return dataclasses.replace(
            base, title=d["title"], situation=d["situation"] or None, correct=d["correct"], wrong=d["wrong"],
            reason=d["reason"] or None, example_before=d["example_before"] or None,
            example_after=d["example_after"] or None, example_lang=d["example_lang"] or None,
            scope_project=d["scope_project"] or None, scope_module=d["scope_module"] or None,
            scope_tool=d["scope_tool"] or None, scope_filetypes=_norm_filetypes(d["scope_filetypes"]),
            tags=d["tags"], recurred_at=None)

    def _update_preview(self) -> None:
        clear_layout(self.preview_box)
        self.preview_box.addWidget(LessonCard(self._preview_lesson(), interactive=False, collapsible=False))

    def _run_test(self) -> None:
        query = self.test_query.text().strip()
        if not query:
            self.test_result.setText("Bitte eine Beispielaufgabe eingeben.")
            return
        d = self.data()
        try:
            rank, hits = self.store.retrieval_test(query, d, self.lesson.id if self.lesson else None,
                                                   project=d["scope_project"] or None)
        except LessonError as exc:
            self.test_result.setText(_esc(f"Noch nicht testbar: {exc}"))
            return
        except sqlite3.Error as exc:
            self.test_result.setText(_esc(f"Datenbankfehler: {exc}"))
            return
        if rank is None:
            verdict = (f"<span style='color:{C['danger']}; font-weight:600'>✕ Nicht gefunden.</span> "
                       "Wörter der Aufgabe in Titel, „Wenn“ oder Tags aufnehmen.")
        elif rank <= 5:
            verdict = f"<span style='color:{C['success']}; font-weight:600'>✓ Rang {rank}</span> – wird gefunden."
        else:
            verdict = f"<span style='color:{C['warning']}; font-weight:600'>Rang {rank}</span> – zu weit hinten."
        own = self.lesson.id if self.lesson else None
        lines = []
        for i, hit in enumerate(hits[:5], 1):
            name = d["title"] if (hit.id == own or (rank == i)) else hit.title
            lines.append(f"{i}. {'<b>' if rank == i else ''}{_esc(name)}{'</b>' if rank == i else ''}")
        self.test_result.setText(verdict + ("<br><br>" + "<br>".join(lines) if lines else ""))

    def _save(self, confirm: bool) -> None:
        d = self.data()
        try:
            if self.lesson is None:
                lesson = self.store.create(d, source="manuell")
            else:
                lesson = self.store.update(self.lesson.id, d)
                if confirm and lesson.status == "entwurf":
                    lesson = self.store.confirm(lesson.id)
        except LessonError as exc:
            self.banner.show_message("error", str(exc))
            return
        except sqlite3.Error as exc:
            self.banner.show_message("error", f"Speichern fehlgeschlagen: {exc}")
            return
        self.lesson = lesson
        self._snapshot = self.data()
        self.saved.emit(lesson.id)


# ---------------------------------------------------------------------------
# Seite


class LessonsPage(QWidget):
    changed = Signal()  # Inhalte geändert (z. B. Anzahl Entwürfe für die Seitenleiste)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.filter_bar.setDirection(QBoxLayout.LeftToRight if self.width() >= 900 else QBoxLayout.TopToBottom)

    def __init__(self, store_getter: Callable[[], LessonStore], parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("Page")
        self.store_getter = store_getter
        self.view = "library"
        self._signature: tuple | None = None
        self._expanded: set[str] = set()  # aufgeklappte Lessons (bleiben es beim Neuladen)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(40, 36, 40, 30)
        self.stack = QStackedWidget()
        outer.addWidget(self.stack)

        # ---- Bibliothek ------------------------------------------------------
        lib = QWidget()
        root = QVBoxLayout(lib)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(14)
        head = QHBoxLayout()
        head.addWidget(label("Lessons Learned", "H1"), 1)
        new = button("＋  Neue Lesson", "primary")
        new.clicked.connect(self.new_lesson)
        head.addWidget(new, 0, Qt.AlignTop)
        root.addLayout(head)

        # Responsiv: Ansichten und Filter nebeneinander, bei schmalem Fenster untereinander
        bar = QBoxLayout(QBoxLayout.LeftToRight)
        bar.setSpacing(14)
        self.filter_bar = bar
        views = QHBoxLayout()
        views.setSpacing(6)
        filters = QHBoxLayout()
        filters.setSpacing(6)
        self.view_group = QButtonGroup(self)
        self.view_buttons: dict[str, Any] = {}
        for key, (text, _) in VIEWS.items():
            b = button(text, "segment")
            b.setCheckable(True)
            b.clicked.connect(lambda _=False, k=key: self.set_view(k))
            self.view_group.addButton(b)
            self.view_buttons[key] = b
            b.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)  # Text nie abschneiden
            views.addWidget(b)
        views.addStretch()
        bar.addLayout(views)
        bar.addLayout(filters, 1)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Suchen …")
        self.search.setClearButtonEnabled(True)
        self._search_timer = QTimer(self, singleShot=True, interval=220)
        self._search_timer.timeout.connect(self.refresh)
        self.search.textChanged.connect(self._search_timer.start)
        filters.addWidget(self.search, 1)
        self.project = QComboBox()
        self.project.setMinimumWidth(150)
        self.project.currentIndexChanged.connect(lambda _: self.refresh())
        filters.addWidget(self.project)
        self.sort = QComboBox()
        for key, text in SORTS.items():
            self.sort.addItem(text, key)
        self.sort.currentIndexChanged.connect(lambda _: self.refresh())
        filters.addWidget(self.sort)
        root.addLayout(bar)

        self.banner = Banner()
        root.addWidget(self.banner)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        holder = QWidget()
        self.cards = QVBoxLayout(holder)
        self.cards.setContentsMargins(0, 0, 6, 0)
        self.cards.setSpacing(8)
        scroll.setWidget(holder)
        root.addWidget(scroll, 1)
        self.stack.addWidget(lib)
        self.library = lib

        # ---- Editor ------------------------------------------------------------
        self.editor = LessonEditor(store_getter)
        self.editor.back.connect(self._leave_editor)
        self.editor.saved.connect(self._editor_saved)
        self.stack.addWidget(self.editor)

        self.view_buttons["library"].setChecked(True)

    @property
    def store(self) -> LessonStore:
        return self.store_getter()

    # ---- Anzeige -----------------------------------------------------------
    def set_view(self, key: str) -> None:
        self.view = key
        self.view_buttons[key].setChecked(True)
        self.refresh()

    def show_library(self) -> None:
        self.stack.setCurrentWidget(self.library)
        self.refresh()

    def refresh(self) -> None:
        if self.stack.currentWidget() is not self.library:
            return
        try:
            counts = self.store.counts()
            values = self.store.scope_values()
            statuses = VIEWS[self.view][1]
            project = self.project.currentData()
            lessons = self.store.list(statuses, project=project, query=self.search.text(),
                                      sort=self.sort.currentData() or "neueste")
        except sqlite3.Error as exc:
            self.banner.show_message("error", f"Die Lessons-Datenbank ist nicht lesbar: {exc}")
            return
        if self.view == "inbox":
            lessons = [l for l in lessons if l.status == "entwurf" or l.recurred_at]
        elif self.view == "library":
            lessons.sort(key=lambda l: not l.recurred_at)  # Warnungen nach oben (stabile Sortierung)

        inbox = counts["entwurf"] + counts["erneut"]
        self.view_buttons["inbox"].setText(f"Posteingang ({inbox})" if inbox else "Posteingang")
        self.view_buttons["archive"].setText(
            f"Archiv ({counts['verworfen'] + counts['veraltet']})" if counts["verworfen"] + counts["veraltet"]
            else "Archiv")

        self.project.blockSignals(True)
        current = self.project.currentData()
        self.project.clear()
        self.project.addItem("Alle Projekte", None)
        for p in values.get("scope_project", []):
            self.project.addItem(p, p)
        self.project.setCurrentIndex(max(0, self.project.findData(current)))
        self.project.blockSignals(False)

        if self.view == "inbox" and counts["entwurf"]:
            self.banner.show_message("info", "Vom Agenten aus deinen Korrekturen erstellt – erst nach dem "
                                             "Bestätigen nutzt er sie.")
        else:
            self.banner.show_message("info", "")

        clear_layout(self.cards)
        for lesson in lessons:
            card = LessonCard(lesson, expanded=lesson.id in self._expanded)
            card.action.connect(self._on_action)
            card.toggled.connect(self._on_toggled)
            self.cards.addWidget(card)
        if not lessons:
            self.cards.addWidget(self._empty_state(counts))
        self.cards.addStretch()
        self._signature = self._current_signature()

    def _empty_state(self, counts: dict[str, int]) -> QWidget:
        if self.search.text().strip() or self.project.currentData():
            text = "Keine Lessons passend zu Suche und Filter."
        elif self.view == "inbox":
            text = "Keine offenen Entwürfe."
        elif self.view == "archive":
            text = "Archiv ist leer."
        else:
            text = ("Noch keine bestätigten Lessons – Entwürfe warten im Posteingang." if counts["entwurf"] else
                    "Noch keine Lessons. Korrigiere den Agenten im Chat oder lege eine an.")
        card = Card()
        lbl = label(text, "Muted", wrap=True)
        lbl.setAlignment(Qt.AlignCenter)
        card.body.addWidget(lbl)
        return card

    def _current_signature(self) -> tuple | None:
        try:
            return self.store.signature()
        except sqlite3.Error:
            return None

    def poll(self) -> None:
        """Vom Hauptfenster regelmäßig aufgerufen: neue Entwürfe des Agenten sofort zeigen."""
        if self.isVisible() and self.stack.currentWidget() is self.library \
                and self._current_signature() != self._signature:
            self.refresh()

    def _on_toggled(self, lesson_id: str, expanded: bool) -> None:
        (self._expanded.add if expanded else self._expanded.discard)(lesson_id)

    # ---- Aktionen ----------------------------------------------------------
    def new_lesson(self, prefill: dict[str, Any] | None = None) -> None:
        self.editor.open_new(prefill if isinstance(prefill, dict) else None)
        self.stack.setCurrentWidget(self.editor)

    def edit_lesson(self, lesson_id: str) -> None:
        lesson = self.store.get(lesson_id)
        if lesson is None:
            self.refresh()
            return
        self.editor.open_lesson(lesson)
        self.stack.setCurrentWidget(self.editor)

    def _on_action(self, name: str, lesson_id: str) -> None:
        store = self.store
        lesson = store.get(lesson_id)
        if lesson is None:
            self.refresh()
            return
        try:
            if name == "edit":
                self.edit_lesson(lesson_id)
                return
            if name == "confirm":
                store.confirm(lesson_id)
            elif name == "reject":
                store.reject(lesson_id)
            elif name == "restore":
                store.set_status(lesson_id, "entwurf" if lesson.status == "verworfen" else "bestaetigt")
            elif name == "obsolete":
                store.set_status(lesson_id, "veraltet")
            elif name == "acknowledge":
                store.acknowledge(lesson_id)
            elif name == "merge":
                if not self._merge(lesson):
                    return
            elif name == "source":
                self._show_source(lesson)
                return
            elif name == "delete":
                if QMessageBox.question(self, "Lesson löschen",
                                        f"„{lesson.title}“ endgültig löschen?\n\nDer Agent bekommt sie danach nicht "
                                        "mehr. Zum Aufbewahren besser „Als veraltet markieren“.") != QMessageBox.Yes:
                    return
                store.delete(lesson_id)
        except (LessonError, sqlite3.Error) as exc:
            QMessageBox.warning(self, "Aktion fehlgeschlagen", str(exc))
        self.refresh()
        self.changed.emit()

    def _merge(self, lesson: Lesson) -> bool:
        targets = [l for l in self.store.list(("bestaetigt", "entwurf")) if l.id != lesson.id]
        if not targets:
            QMessageBox.information(self, "Zusammenführen", "Es gibt keine andere Lesson zum Zusammenführen.")
            return False
        names = [f"{l.title}  ({l.status_label})" for l in targets]
        choice, ok = QInputDialog.getItem(
            self, "Zusammenführen",
            f"„{lesson.title}“ ist ein Doppel von …\n\n(Vorkommen und Zähler wandern dorthin, der Entwurf wird entfernt.)",
            names, 0, False)
        if not ok:
            return False
        self.store.merge_into(lesson.id, targets[names.index(choice)].id)
        return True

    def _show_source(self, lesson: Lesson) -> None:
        occ = self.store.occurrences(lesson.id)
        box = QMessageBox(self)
        box.setWindowTitle("Gesprächsausschnitt")
        if not occ:
            box.setText("Diese Lesson wurde manuell angelegt – es gibt keinen Gesprächsausschnitt.")
        else:
            box.setText(f"„{lesson.title}“ – {len(occ)}× im Chat aufgetreten.\n\n"
                        "Die Ausschnitte stehen unter „Details“.")
            parts = []
            for o in occ:
                where = " · ".join(filter(None, [_when(o.get("created_at")), o.get("session_id")]))
                parts.append(f"— {where} —\n\n{o.get('excerpt') or '(kein Ausschnitt übergeben)'}")
            box.setDetailedText("\n\n".join(parts))
        box.exec()

    def _leave_editor(self) -> None:
        if not self.confirm_leave():
            return
        self.show_library()

    def _editor_saved(self, _lesson_id: str) -> None:
        self.show_library()
        self.changed.emit()

    def confirm_leave(self) -> bool:
        """Fragt nach, wenn der Editor ungespeicherte Änderungen hat."""
        if self.stack.currentWidget() is not self.editor or not self.editor.dirty:
            return True
        answer = QMessageBox.question(self, "Ungespeicherte Änderungen",
                                      "Die Lesson wurde geändert. Änderungen verwerfen?")
        if answer != QMessageBox.Yes:
            return False
        self.editor._snapshot = self.editor.data()
        return True

    def discard_editor(self) -> None:
        """Nach dem Verlassen der Seite wieder mit der Bibliothek beginnen."""
        if self.stack.currentWidget() is self.editor:
            self.stack.setCurrentWidget(self.library)
