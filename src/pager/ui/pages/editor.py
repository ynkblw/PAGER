"""Workflow-Editor: Workflows ohne YAML-Kenntnisse anlegen und bearbeiten."""

from __future__ import annotations

import copy
from pathlib import Path

from pydantic import ValidationError
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QFont, QTextCursor
from PySide6.QtWidgets import (
    QAbstractItemView, QGridLayout, QCheckBox, QComboBox, QFormLayout, QHBoxLayout, QLineEdit, QMenu, QMessageBox, QPlainTextEdit,
    QScrollArea, QSizePolicy, QSpinBox, QStackedWidget, QTreeWidget, QTreeWidgetItem, QVBoxLayout,
    QWidget,
)

from pager.agent.profiles import MODEL_SUGGESTIONS
from pager.config import Settings, user_workflow_dir
from pager.core import authoring as A
from pager.core.workflow import AgentStepConfig, Question
from pager.ui.widgets.agent_console import AgentConsole
from pager.ui.theme import shadow
from pager.ui.widgets.common import (
    Banner, Card, ElideLabel, FlexLabel, HelpButton, adapt_forms, button, clear_layout, hint, hline, label,
)
from pager.ui.widgets.editor_widgets import (
    ColorSwatches, ConditionEditor, DefaultEditor, EmojiButton, FixedFilesEditor, FlowLayout, OptionsEditor,
    type_combo,
)
from pager.ui.widgets.fields import create_field

LABEL_WIDTH = 140
RESULT_MODES = {
    "text": "💬  Antwort als Text anzeigen",
    "files": "📁  Nur Dateien des Agenten zum Speichern",
}


def _form() -> QFormLayout:
    form = QFormLayout()
    form.setLabelAlignment(Qt.AlignLeft | Qt.AlignTop)
    form.setHorizontalSpacing(20)
    form.setVerticalSpacing(14)
    form.setFieldGrowthPolicy(QFormLayout.ExpandingFieldsGrow)
    return form


def _row(form: QFormLayout, text: str, widget: QWidget, note: str = "", help_text: str = "") -> QWidget:
    """Fügt eine Zeile hinzu und gibt das Feld-Widget zurück (für ``setRowVisible``).

    ``note``: kurze Erklärung unter dem Feld, ``help_text``: ausführliche Fassung hinter „?“."""
    if note:
        box = QWidget()
        lay = QVBoxLayout(box)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)
        lay.addWidget(widget)
        lay.addWidget(hint(note, help_text))
        box.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        widget = box
    lbl = label(text)
    lbl.setFixedWidth(LABEL_WIDTH)
    lbl.setContentsMargins(0, 8, 0, 0)
    form.addRow(lbl, widget)
    return widget


class _Collapsible(QWidget):
    def __init__(self, title: str):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)
        self.title = title
        self.toggle = button(f"▸  {title}", "link")
        self.toggle.clicked.connect(self._flip)
        lay.addWidget(self.toggle, 0, Qt.AlignLeft)
        self.body = QWidget()
        self.form = _form()
        self.body.setLayout(self.form)
        self.body.hide()
        lay.addWidget(self.body)

    def _flip(self):
        self.body.setVisible(self.body.isHidden())
        self.toggle.setText(f"{'▾' if self.body.isVisible() else '▸'}  {self.title}")


class _FormPage(QWidget):
    changed = Signal()

    def __init__(self, title: str, subtitle: str, help_text: str = ""):
        super().__init__()
        self._loading = False
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(0, 0, 0, 0)
        self.lay.setSpacing(16)
        self.card = Card(spacing=16, margins=26)
        self.title = label(title, "H1", wrap=True)
        self.subtitle = FlexLabel(subtitle, "Muted")  # kurz, bricht bei schmalem Fenster um
        self.help_btn = HelpButton(help_text, title)
        self.help_btn.setVisible(bool(help_text))
        sub_row = QHBoxLayout()
        sub_row.setSpacing(6)
        sub_row.addWidget(self.subtitle)
        sub_row.addWidget(self.help_btn, 0, Qt.AlignTop)
        sub_row.addStretch(1)
        self.card.body.addWidget(self.title)
        self.card.body.addLayout(sub_row)
        self.card.body.addWidget(hline())
        self.form = _form()
        self.card.body.addLayout(self.form)
        self.lay.addWidget(self.card)

    def _emit(self, *_):
        if not self._loading:
            self.changed.emit()



# ---------------------------------------------------------------------------
# Allgemein


FIXED_FILES_HELP = (
    "Diese Dateien gibt PAGER bei <b>jedem Lauf</b> automatisch mit – z. B. eine Vorlage, eine Norm oder eine "
    "Preisliste. Der Nutzer muss sie nicht hochladen.<br><br>Im Arbeitsordner des Laufs liegen sie unter "
    "<code>eingaben/_fest/</code>, in der Prompt-Vorlage erscheinen sie in <code>{{ dateien_liste }}</code> und "
    "<code>{{ dateien_pfade }}</code> als „Feste Unterlagen“. Bei Copilot Chat wird ihr Inhalt eingebettet.<br><br>"
    "Dateien im Ordner der Workflow-Datei werden relativ gespeichert und wandern mit einem geteilten Ordner mit.")
MODEL_HELP = (
    "Legt fest, mit welchem KI-Modell dieser Workflow arbeitet – unabhängig von der Einstellung "
    "<i>Verbindung zur KI → Modell</i>. Gilt für Agent-Fenster und den abschließenden Auftrag.<br><br>"
    "Beispiele für Claude Code: <code>opus</code>, <code>sonnet</code>, <code>haiku</code>. Bietet der Agent das "
    "Modell nicht an, arbeitet er mit seinem Standard.<br><br>Leer = Modell aus den Einstellungen.")


class GeneralForm(_FormPage):
    location_changed = Signal(object)  # Path

    def __init__(self, settings: Settings | None = None):
        super().__init__("Allgemein", "Name und Aussehen auf der Startseite.")
        self.settings = settings or Settings()
        self.draft: dict = {}

        self.name = QLineEdit()
        self.name.setPlaceholderText("z. B. Lieferantenbewertung")
        _row(self.form, "Name *", self.name)

        self.description = QPlainTextEdit()
        self.description.setPlaceholderText("Wobei hilft der Workflow? Steht auf der Kachel.")
        self.description.setFixedHeight(76)
        _row(self.form, "Beschreibung", self.description)

        look = QWidget()
        lr = FlowLayout(look, spacing=16)  # bricht bei schmalem Fenster um
        self.icon = EmojiButton()
        lr.addWidget(self.icon)
        self.colors = ColorSwatches()
        lr.addWidget(self.colors)
        _row(self.form, "Symbol & Farbe", look)
        self.background = ColorSwatches(A.BACKGROUNDS)
        _row(self.form, "Hintergrund", self.background, "Farbe der Kachel. Weiß = keine.")

        self.category = QComboBox()
        self.category.setEditable(True)
        self.category.setMinimumWidth(200)
        _row(self.form, "Kategorie", self.category, "Gruppiert die Kacheln.")

        self.result_mode = QComboBox()
        for key, text in RESULT_MODES.items():
            self.result_mode.addItem(text, key)
        self.result_mode.setMinimumWidth(200)
        _row(self.form, "Rückgabe", self.result_mode, "Was am Ende angezeigt wird.",
             "<b>Antwort als Text</b>: PAGER zeigt die Antwort des Agenten.<br><br>"
             "<b>Nur Dateien</b>: Die Chat-Antwort wird nicht angezeigt. PAGER listet stattdessen die Dateien, die "
             "der Agent im Arbeitsordner anlegt, zum Öffnen und Speichern.<br><br>Gilt für „KI-Agent über ACP“ und "
             "den Demo-Modus – bei Copilot Chat wird immer die eingefügte Antwort gezeigt.")
        self.final_request = QCheckBox("Auftrag am Ende senden")
        _row(self.form, "Abschluss", self.final_request, "Aus, wenn schon in Agent-Fenstern gearbeitet wird.",
             "Abschalten bei Workflows, in denen schon vorher in Agent-Fenstern mit dem Agenten gearbeitet wird. "
             "„Abschließen“ beendet den Workflow dann ohne weiteren Auftrag – angezeigt werden die Dateien des "
             "Agenten bzw. die Angaben und Gesprächsverläufe. Die Prompt-Vorlage wird dann nicht genutzt.")

        self.model = QComboBox()
        self.model.setEditable(True)
        self.model.setMinimumWidth(200)
        self.model.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        _row(self.form, "KI-Modell", self.model, "Leer = Modell aus den Einstellungen.", MODEL_HELP)

        self.fixed_files = FixedFilesEditor()
        _row(self.form, "Feste Dateien", self.fixed_files, "Gehen bei jedem Lauf automatisch mit.",
             FIXED_FILES_HELP)

        self.location = QComboBox()
        self.location_row = _row(self.form, "Speicherort", self.location)
        self.path_label = label("", "Faint", wrap=True)
        self.path_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.path_row = _row(self.form, "Datei", self.path_label)

        adv = _Collapsible("Erweitert")
        self.card.body.addWidget(adv)
        self.wf_id = QLineEdit()
        _row(adv.form, "ID", self.wf_id, "Kurzname, zugleich Dateiname.")
        self.output = QLineEdit()
        self.output.setPlaceholderText("ergebnis.md")
        _row(adv.form, "Ergebnis-Datei", self.output)
        self.order = QSpinBox()
        self.order.setRange(0, 999)
        self.order.setMaximumWidth(120)
        _row(adv.form, "Reihenfolge", self.order, "Kleiner = weiter vorne.")
        self.lay.addStretch()

        self.name.textChanged.connect(self._on_name)
        self.description.textChanged.connect(lambda: self._set("description", self.description.toPlainText()))
        self.icon.changed.connect(lambda v: self._set("icon", v))
        self.colors.changed.connect(lambda v: self._set("color", v))
        self.background.changed.connect(lambda v: self._set("background", v))
        self.category.currentTextChanged.connect(lambda v: self._set("category", v.strip()))
        self.wf_id.textChanged.connect(lambda v: self._set("id", v.strip()))
        self.output.textChanged.connect(lambda v: self._set("output_name", v.strip()))
        self.order.valueChanged.connect(lambda v: self._set("order", v))
        self.result_mode.currentIndexChanged.connect(
            lambda: self._set("result_mode", self.result_mode.currentData()))
        self.final_request.toggled.connect(self._on_final_request)
        self.model.currentTextChanged.connect(lambda v: self._set("model", v.strip()))
        self.fixed_files.changed.connect(lambda: self._set("fixed_files", list(self.fixed_files.files)))
        self.location.currentIndexChanged.connect(
            lambda: not self._loading and self.location_changed.emit(self.location.currentData()))

    def load(self, draft: dict, categories: list[str], source: Path | None,
             locations: list[tuple[str, Path]], target: Path | None):
        self._loading = True
        self.draft = draft
        self.name.setText(draft["name"])
        self.description.setPlainText(draft.get("description") or "")
        self.icon.setText(draft.get("icon") or "🤖")
        self.colors.set_color(draft.get("color") or "")
        self.background.set_color(draft.get("background") or "")
        self.category.clear()
        self.category.addItems(sorted(set(categories) | {draft.get("category") or "Allgemein"}))
        self.category.setCurrentText(draft.get("category") or "Allgemein")
        self.wf_id.setText(draft["id"])
        self.output.setText(draft.get("output_name") or "")
        self.order.setValue(int(draft.get("order") or 100))
        self.result_mode.setCurrentIndex(max(0, self.result_mode.findData(draft.get("result_mode") or "text")))
        self.final_request.setChecked(draft.get("final_request", True) is not False)
        self.model.clear()
        self.model.addItems(MODEL_SUGGESTIONS.get(self.settings.agent, [""]))
        default = self.settings.agent_model.strip() or "Standard des Agenten"
        self.model.lineEdit().setPlaceholderText(f"wie Einstellungen ({default})")
        self.model.setCurrentText(draft.get("model") or "")
        base = source.parent if source is not None else target
        self.fixed_files.load(draft.get("fixed_files") or [], base)

        self.location.clear()
        for text, path in locations:
            self.location.addItem(text, path)
        if target:
            self.location.setCurrentIndex(max(0, self.location.findData(target)))
        self.form.setRowVisible(self.location_row, source is None)
        self.form.setRowVisible(self.path_row, source is not None)
        self.path_label.setText(str(source or ""))
        self._loading = False

    def _set(self, key: str, value):
        if self._loading:
            return
        self.draft[key] = value
        self.changed.emit()

    def _on_final_request(self, on: bool):
        self._set("final_request", on)

    def _on_name(self, text: str):
        if self._loading:
            return
        old = self.draft["name"]
        self.draft["name"] = text
        # ID folgt dem Namen, solange sie automatisch aus dem Namen erzeugt wurde (nicht von Hand
        # vergeben). Gespeicherte Dateien werden beim nächsten Speichern passend umbenannt.
        if A.is_auto_id(self.draft["id"], old, "-") or not self.draft["id"]:
            self.draft["id"] = A.slugify(text, "-") or "workflow"
            self._loading = True
            self.wf_id.setText(self.draft["id"])
            self._loading = False
        self.changed.emit()


# ---------------------------------------------------------------------------
# Schritt


class StepForm(_FormPage):
    SUBTITLES = {
        False: "Fragen, die zusammen auf einer Seite stehen.",
        True: "Direkter Chat mit dem KI-Agenten.",
    }
    AGENT_HELP = ("Ein Agent-Fenster zeigt den Output des KI-Agenten und lässt den Nutzer direkt mit ihm schreiben. "
                  "Das Ergebnis steht danach in der Prompt-Vorlage zur Verfügung.<br><br>Voraussetzung: Übergabe "
                  "„KI-Agent über ACP“ oder Demo-Modus.")

    def __init__(self):
        super().__init__("Schritt", self.SUBTITLES[False])
        self.step: dict = {}
        self.draft: dict = {}
        self.step_title = QLineEdit()
        _row(self.form, "Titel *", self.step_title)
        self.description = QPlainTextEdit()
        self.description.setFixedHeight(70)
        self.description.setPlaceholderText("Optionaler Erklärungstext oberhalb der Fragen")
        _row(self.form, "Beschreibung", self.description)

        # Agent-Fenster
        mono = QFont("Consolas")
        mono.setStyleHint(QFont.Monospace)
        self.agent_prompt = QPlainTextEdit()
        self.agent_prompt.setFont(mono)
        self.agent_prompt.setMinimumHeight(150)
        self.agent_prompt.setPlaceholderText(
            "Erste Nachricht an den Agenten, z. B.\nPrüfe die Angaben zu {{ anzeige.<id> }} und stelle Rückfragen.\n\n"
            "Leer lassen, wenn der Nutzer das Gespräch selbst beginnt.")
        self.agent_prompt_row = _row(
            self.form, "Startnachricht", self.agent_prompt, "Bausteine wie in der Prompt-Vorlage.",
            "Verfügbar sind dieselben Bausteine wie in der Prompt-Vorlage, z. B.<br>"
            "<code>{{ anzeige.&lt;id&gt; }}</code>, <code>{{ answers.&lt;id&gt; }}</code>, "
            "<code>{{ agent.&lt;fenster&gt;.antwort }}</code>.<br><br>Hochgeladene Dateien liegen im Arbeitsordner: "
            "<code>{{ dateien_pfade }}</code>.")
        opts = QWidget()
        ol = QVBoxLayout(opts)
        ol.setContentsMargins(0, 0, 0, 0)
        ol.setSpacing(6)
        # kurze Texte (Checkboxen brechen nicht um), ausführlich im Tooltip
        self.auto_start = QCheckBox("Automatisch senden")
        self.auto_start.setToolTip("Startnachricht beim Öffnen des Agent-Fensters automatisch senden")
        self.require_reply = QCheckBox("„Weiter“ erst nach Antwort")
        self.require_reply.setToolTip("„Weiter“ ist erst möglich, wenn der Agent mindestens einmal geantwortet hat")
        for w in (self.auto_start, self.require_reply):
            ol.addWidget(w)
        self.agent_opts_row = _row(self.form, "Verhalten", opts)

        # Anzeige: Bestandteile des Agent-Fensters ein-/ausblenden
        disp = QWidget()
        grid = FlowLayout(disp, spacing=12)  # bricht bei schmalem Fenster um
        self.display_checks: dict[str, QCheckBox] = {}
        for i, (key, text, hint) in enumerate(A.AGENT_DISPLAY):
            box = QCheckBox(text)
            box.setToolTip(hint)
            box.toggled.connect(lambda v, k=key: self._set_agent(k, v))
            grid.addWidget(box)
            self.display_checks[key] = box
        self.agent_display_row = _row(
            self.form, "Anzeige", disp, "Was das Agent-Fenster zeigt.",
            "Antworttext, Rückfragen und Freigabe-Anfragen sind immer sichtbar, ACP-Rohdaten im Entwicklermodus."
            "<br><br>" + "<br>".join(f"<b>{text}</b>: {tip}" for _, text, tip in A.AGENT_DISPLAY))
        self.agent_placeholder = QLineEdit()
        self.agent_placeholder.setPlaceholderText("Nachricht an den Agenten … (Strg+Enter sendet)")
        self.agent_placeholder_row = _row(self.form, "Eingabehinweis", self.agent_placeholder)

        self.condition = ConditionEditor("Schritt")
        _row(self.form, "Sichtbarkeit", self.condition)
        adv = _Collapsible("Erweitert")
        self.card.body.addWidget(adv)
        self.step_id = QLineEdit()
        self.step_id_row = _row(adv.form, "ID", self.step_id)

        # Live-Vorschau des Agent-Fensters
        self.preview_card = Card(spacing=12, margins=22)
        self.preview_card.body.addWidget(label("👁  So sieht das Agent-Fenster aus (Beispielinhalt)", "H3", wrap=True))
        self.preview_host = QVBoxLayout()
        self.preview_card.body.addLayout(self.preview_host)
        self.lay.addWidget(self.preview_card)
        self.preview_timer = QTimer(self, singleShot=True, interval=200)
        self.preview_timer.timeout.connect(self._render_preview)
        self.lay.addStretch()

        self.step_title.textChanged.connect(self._on_title)
        self.description.textChanged.connect(self._on_desc)
        self.condition.changed.connect(self._on_condition)
        self.step_id.textChanged.connect(self._on_id)
        self.agent_prompt.textChanged.connect(lambda: self._set_agent("prompt", self.agent_prompt.toPlainText()))
        self.auto_start.toggled.connect(lambda v: self._set_agent("auto_start", v))
        self.require_reply.toggled.connect(lambda v: self._set_agent("require_reply", v))
        self.agent_placeholder.textChanged.connect(lambda v: self._set_agent("placeholder", v))

    @property
    def is_agent(self) -> bool:
        return A.is_agent_step(self.step)

    def load(self, step: dict, draft: dict, number: int):
        self._loading = True
        self.step, self.draft = step, draft
        agent = self.is_agent
        self.title.setText(f"{'💬 Agent-Fenster' if agent else 'Schritt'} {number}")
        self.subtitle.setText(self.SUBTITLES[agent])
        self.help_btn.help_text, self.help_btn.help_title = self.AGENT_HELP, "Agent-Fenster"
        self.help_btn.setVisible(agent)
        self.step_title.setText(step["title"])
        self.description.setPlainText(step.get("description") or "")
        self.description.setPlaceholderText("Optionaler Erklärungstext oberhalb des Agent-Fensters" if agent
                                            else "Optionaler Erklärungstext oberhalb der Fragen")
        for row in (self.agent_prompt_row, self.agent_opts_row, self.agent_placeholder_row,
                    self.agent_display_row):
            self.form.setRowVisible(row, agent)
        cfg = {**A.AGENT_DEFAULTS, **(step.get("agent") or {})}
        self.agent_prompt.setPlainText(cfg["prompt"] or "")
        self.auto_start.setChecked(bool(cfg["auto_start"]))
        self.require_reply.setChecked(bool(cfg["require_reply"]))
        for key, box in self.display_checks.items():
            box.setChecked(bool(cfg[key]))
        self.agent_placeholder.setText(cfg["placeholder"] or "")
        self.preview_card.setVisible(agent)
        self.condition.load(step.get("show_if"), A.earlier_questions(draft, step))
        self.step_id.setText(step["id"])
        self._loading = False
        if agent:
            self._render_preview()

    def _set_agent(self, key: str, value):
        if self._loading or not self.is_agent:
            return
        self.step.setdefault("agent", dict(A.AGENT_DEFAULTS))[key] = value
        if key in self.display_checks or key == "placeholder":
            self.preview_timer.start()
        self.changed.emit()

    def _render_preview(self):
        clear_layout(self.preview_host)
        if not self.is_agent:
            return
        cfg = {**A.AGENT_DEFAULTS, **(self.step.get("agent") or {})}
        try:
            config = AgentStepConfig.model_validate(cfg)
        except ValidationError:
            return
        console = AgentConsole(config)
        console.setMinimumHeight(420)
        console.preview()
        self.preview_host.addWidget(console)

    def _taken_ids(self) -> list[str]:
        taken = [s["id"] for s in self.draft["steps"] if s is not self.step]
        return taken + (A.question_ids(self.draft) if self.is_agent else [])

    def _on_title(self, text: str):
        if self._loading:
            return
        if A.is_auto_id(self.step["id"], self.step["title"]):
            old = self.step["id"]
            self.step["id"] = A.unique_id(A.slugify(text) or "schritt", self._taken_ids())
            if self.is_agent:
                A.rename_agent_step(self.draft, old, self.step["id"])
            self._loading = True
            self.step_id.setText(self.step["id"])
            self._loading = False
        self.step["title"] = text
        self.changed.emit()

    def _on_desc(self):
        if not self._loading:
            self.step["description"] = self.description.toPlainText()
            self.changed.emit()

    def _on_condition(self):
        self.step["show_if"] = self.condition.condition()
        self._emit()

    def _on_id(self, text: str):
        if not self._loading:
            if self.is_agent:
                A.rename_agent_step(self.draft, self.step["id"], text.strip())
            self.step["id"] = text.strip()
            self.changed.emit()


# ---------------------------------------------------------------------------
# Frage


class QuestionForm(_FormPage):
    def __init__(self):
        super().__init__("Frage", "Was soll der Nutzer angeben?")
        self.q: dict = {}
        self.draft: dict = {}

        self.qtype = type_combo()
        self.type_hint = FlexLabel("", "Faint")  # bricht bei schmalem Fenster um
        type_box = QWidget()
        tl = QVBoxLayout(type_box)
        tl.setContentsMargins(0, 0, 0, 0)
        tl.setSpacing(4)
        tl.addWidget(self.qtype)
        tl.addWidget(self.type_hint)
        _row(self.form, "Art der Eingabe", type_box)

        self.qlabel = QLineEdit()
        self.qlabel.setPlaceholderText("z. B. Wie viele Stück werden pro Jahr benötigt?")
        _row(self.form, "Frage *", self.qlabel)
        self.required = QCheckBox("Pflichtfeld")
        self.required.setToolTip("Muss ausgefüllt werden, bevor es weitergeht")
        _row(self.form, "", self.required)
        self.help = QLineEdit()
        self.help.setPlaceholderText("Optionaler Hinweis unter der Frage")
        _row(self.form, "Hilfetext", self.help)
        self.placeholder = QLineEdit()
        self.placeholder.setPlaceholderText("Grauer Beispieltext im leeren Feld")
        self.placeholder_row = _row(self.form, "Platzhalter", self.placeholder)

        self.options = OptionsEditor()
        self.options_row = _row(self.form, "Antwortoptionen", self.options)

        rng = QWidget()
        rl = QHBoxLayout(rng)
        rl.setContentsMargins(0, 0, 0, 0)
        self.min = QLineEdit()
        self.min.setPlaceholderText("min.")
        self.max = QLineEdit()
        self.max.setPlaceholderText("max.")
        for w in (self.min, self.max):
            w.setMaximumWidth(110)
        rl.addWidget(self.min)
        rl.addWidget(label("bis"))
        rl.addWidget(self.max)
        rl.addStretch()
        self.range_row = _row(self.form, "Wertebereich", rng)
        self.unit = QLineEdit()
        self.unit.setPlaceholderText("z. B. Stk., €, kg")
        self.unit.setMaximumWidth(200)
        self.unit_row = _row(self.form, "Einheit", self.unit)

        sl = QWidget()
        sll = QHBoxLayout(sl)
        sll.setContentsMargins(0, 0, 0, 0)
        self.scale_lo = QLineEdit()
        self.scale_lo.setPlaceholderText("links, z. B. gering")
        self.scale_hi = QLineEdit()
        self.scale_hi.setPlaceholderText("rechts, z. B. hoch")
        sll.addWidget(self.scale_lo)
        sll.addWidget(self.scale_hi)
        self.scale_row = _row(self.form, "Skalen-Beschriftung", sl)

        self.filter = QComboBox()
        self.filter.setEditable(True)
        for name, flt in A.FILE_FILTER_PRESETS.items():
            self.filter.addItem(name, flt)
        self.filter_row = _row(self.form, "Erlaubte Dateien", self.filter, "Vorlage wählen oder eigenen Filter.",
                               "Eigener Filter: Name und Muster in Klammern, z. B. „Zeichnungen (*.pdf *.dxf)“.")

        self.default = DefaultEditor()
        self.default_row = _row(self.form, "Standardwert", self.default)
        self.condition = ConditionEditor()
        _row(self.form, "Sichtbarkeit", self.condition)

        adv = _Collapsible("Erweitert")
        self.card.body.addWidget(adv)
        self.qid = QLineEdit()
        self.qid_row = _row(adv.form, "ID", self.qid, "Name der Antwort in der Prompt-Vorlage.",
                            "Damit greift die Prompt-Vorlage auf die Antwort zu, z. B. "
                            "<code>{{ anzeige.&lt;id&gt; }}</code>. Umbenennen passt Bedingungen und Prompt "
                            "automatisch an.")

        # Live-Vorschau
        self.preview_card = Card(spacing=12, margins=22)
        head = QHBoxLayout()
        head.addWidget(label("👁  So sieht die Frage im Workflow aus", "H3", wrap=True), 1)
        self.preview_card.body.addLayout(head)
        self.preview_host = QVBoxLayout()
        self.preview_card.body.addLayout(self.preview_host)
        self.lay.addWidget(self.preview_card)
        self.lay.addStretch()
        self.preview_timer = QTimer(self, singleShot=True, interval=150)
        self.preview_timer.timeout.connect(self._render_preview)

        self.qtype.currentIndexChanged.connect(self._on_type)
        self.qlabel.textChanged.connect(self._on_label)
        self.required.toggled.connect(lambda v: self._set("required", v))
        self.help.textChanged.connect(lambda v: self._set("help", v))
        self.placeholder.textChanged.connect(lambda v: self._set("placeholder", v))
        self.options.changed.connect(self._on_options)
        self.min.textChanged.connect(lambda v: self._set_num("min", v))
        self.max.textChanged.connect(lambda v: self._set_num("max", v))
        self.unit.textChanged.connect(lambda v: self._set("unit", v.strip()))
        self.scale_lo.textChanged.connect(self._on_scale_labels)
        self.scale_hi.textChanged.connect(self._on_scale_labels)
        self.filter.currentTextChanged.connect(self._on_filter)
        self.default.changed.connect(self._after_change)
        self.condition.changed.connect(self._on_condition)
        self.qid.editingFinished.connect(self._on_id)

    def load(self, q: dict, draft: dict):
        self._loading = True
        self.q, self.draft = q, draft
        self.qtype.setCurrentIndex(max(0, self.qtype.findData(q["type"])))
        self.qlabel.setText(q["label"])
        self.required.setChecked(bool(q.get("required")))
        self.help.setText(q.get("help") or "")
        self.placeholder.setText(q.get("placeholder") or "")
        self.options.load(q["options"])
        self.min.setText("" if q.get("min") is None else A.fmt_plain(q["min"]))
        self.max.setText("" if q.get("max") is None else A.fmt_plain(q["max"]))
        self.unit.setText(q.get("unit") or "")
        labels = list(q.get("scale_labels") or []) + ["", ""]
        self.scale_lo.setText(labels[0])
        self.scale_hi.setText(labels[1] if len(q.get("scale_labels") or []) > 1 else "")
        preset = next((n for n, f in A.FILE_FILTER_PRESETS.items() if f == q.get("filter")), None)
        self.filter.setCurrentText(preset or q.get("filter") or "Alle Dateien")
        self.default.load(q)
        self.condition.load(q.get("show_if"), A.earlier_questions(draft, q))
        self.qid.setText(q["id"])
        self._update_rows()
        self._loading = False
        self._render_preview()

    # ---- Änderungen ----------------------------------------------------
    def _set(self, key: str, value):
        if self._loading:
            return
        self.q[key] = value
        self._after_change()

    def _set_num(self, key: str, text: str):
        if self._loading:
            return
        text = text.strip()
        if not text:
            self.q[key] = None
        else:
            try:
                self.q[key] = A.parse_number(text)
            except ValueError:
                return
        self._after_change()

    def _after_change(self):
        if self._loading:
            return
        self.preview_timer.start()
        self.changed.emit()

    def _on_type(self):
        if self._loading:
            return
        self.q["type"] = self.qtype.currentData()
        A.ensure_type_defaults(self.q)
        if self.q.get("default") is not None and not DefaultEditor.supports(self.q["type"]):
            self.q["default"] = None
        self.load(self.q, self.draft)  # Felder je nach Typ neu aufbauen
        self.changed.emit()

    def _on_label(self, text: str):
        if self._loading:
            return
        if A.is_auto_id(self.q["id"], self.q["label"]):
            new_id = A.unique_id(A.slugify(text) or "frage", A.question_ids(self.draft, exclude=self.q))
            A.rename_question(self.draft, self.q["id"], new_id)
            self.q["id"] = new_id
            self._loading = True
            self.qid.setText(new_id)
            self._loading = False
        self.q["label"] = text
        self._after_change()

    def _on_id(self):
        new_id = A.slugify(self.qid.text()) or self.q["id"]
        new_id = A.unique_id(new_id, A.question_ids(self.draft, exclude=self.q)) if new_id != self.q["id"] else new_id
        if new_id != self.q["id"]:
            A.rename_question(self.draft, self.q["id"], new_id)
            self.q["id"] = new_id
            self.changed.emit()
        self.qid.setText(new_id)

    def _on_options(self):
        self.default.load(self.q)
        self._after_change()

    def _on_scale_labels(self):
        if self._loading:
            return
        lo, hi = self.scale_lo.text().strip(), self.scale_hi.text().strip()
        self.q["scale_labels"] = [lo, hi] if (lo or hi) else []
        self._after_change()

    def _on_filter(self, text: str):
        if self._loading:
            return
        self.q["filter"] = A.FILE_FILTER_PRESETS.get(text, text.strip())
        self._after_change()

    def _on_condition(self):
        self.q["show_if"] = self.condition.condition()
        self._after_change()

    # ---- Darstellung -----------------------------------------------------
    def _update_rows(self):
        t = self.q["type"]
        icon, name, desc = A.QUESTION_TYPES[t]
        self.type_hint.setText(desc)
        self.form.setRowVisible(self.placeholder_row, t in A.PLACEHOLDER_TYPES)
        self.form.setRowVisible(self.options_row, t in A.OPTION_TYPES)
        self.form.setRowVisible(self.range_row, t in A.RANGE_TYPES)
        self.form.setRowVisible(self.unit_row, t in A.UNIT_TYPES)
        self.form.setRowVisible(self.scale_row, t == "scale")
        self.form.setRowVisible(self.filter_row, t in A.FILE_TYPES)
        self.form.setRowVisible(self.default_row, DefaultEditor.supports(t))

    def _render_preview(self):
        clear_layout(self.preview_host)
        try:
            question = Question.model_validate(A.clean_question(self.q))
        except (ValidationError, ValueError, TypeError) as exc:
            msg = exc.errors()[0]["msg"].removeprefix("Value error, ") if isinstance(exc, ValidationError) else exc
            self.preview_host.addWidget(label(f"Vorschau nicht möglich: {msg}", "Muted", wrap=True))
            return
        field = create_field(question)
        self.preview_host.addWidget(field)


# ---------------------------------------------------------------------------
# Prompt


class PromptForm(_FormPage):
    def __init__(self):
        super().__init__(
            "Prompt-Vorlage", "Wird mit den Antworten gefüllt und an den Agenten übergeben.",
            "Dieser Text wird mit den Antworten gefüllt und an Copilot bzw. den KI-Agenten übergeben.<br><br>"
            "Ein Klick auf einen Baustein fügt ihn an der Cursorposition ein. Inhalte hochgeladener Dateien "
            "werden automatisch als „Anhänge“ ans Ende gesetzt.<br><br><b>Für Fortgeschrittene:</b> Die Vorlage "
            "nutzt Jinja2, z. B. <code>{% if answers.&lt;id&gt; %} … {% endif %}</code> für Abschnitte, die nur bei "
            "bestimmten Antworten erscheinen.")
        self.draft: dict = {}
        self.unused = Banner()
        self.card.body.addWidget(self.unused)
        self.chips_host = QWidget()
        self.chips = FlowLayout(self.chips_host)
        self.card.body.addWidget(label("Bausteine", "H3"))
        self.card.body.addWidget(self.chips_host)

        self.editor = QPlainTextEdit()
        mono = QFont("Consolas")
        mono.setStyleHint(QFont.Monospace)
        mono.setPointSizeF(self.font().pointSizeF() * 0.95)
        self.editor.setFont(mono)
        self.editor.setMinimumHeight(280)
        self.editor.setPlaceholderText("Leer lassen, um die Standardvorlage zu verwenden "
                                       "(alle Antworten als Tabelle + Dateiliste).")
        self.card.body.addWidget(self.editor)
        row = QHBoxLayout()
        self.std_btn = button("Standardvorlage einfügen")
        self.std_btn.setToolTip("Standardvorlage als Startpunkt einfügen")
        self.std_btn.clicked.connect(self._insert_default)
        row.addWidget(self.std_btn)
        row.addStretch()
        self.card.body.addLayout(row)

        self.preview_card = Card(spacing=10, margins=22)
        self.preview_card.body.addWidget(label("👁  Vorschau mit Beispielantworten", "H3", wrap=True))
        self.preview = QPlainTextEdit()
        self.preview.setReadOnly(True)
        self.preview.setFont(mono)
        self.preview.setMinimumHeight(220)
        self.preview_card.body.addWidget(self.preview)
        self.lay.addWidget(self.preview_card)
        self.lay.addStretch()

        self.timer = QTimer(self, singleShot=True, interval=250)
        self.timer.timeout.connect(self._render_preview)
        self.editor.textChanged.connect(self._on_text)

    def load(self, draft: dict):
        self._loading = True
        self.draft = draft
        self.unused.show_message("warning", "" if draft.get("final_request", True) is not False else
                                 "Dieser Workflow sendet am Ende keinen Auftrag an den Agenten (Allgemein → "
                                 "Abschluss). Die Prompt-Vorlage wird deshalb nicht verwendet.")
        self.editor.setPlainText(draft.get("prompt") or "")
        self.editor.moveCursor(QTextCursor.End)
        clear_layout(self.chips)
        chips = [("📋 Alle Antworten (Tabelle)", "{{ antworten_tabelle }}"),
                 ("📎 Liste der Unterlagen", "{{ dateien_liste }}"),
                 ("📅 Heutiges Datum", "{{ heute }}")]
        for s in draft["steps"]:
            if A.is_agent_step(s):
                chips.append((f"💬 {s['title']}: Antwort", f"{{{{ agent.{s['id']}.antwort }}}}"))
                chips.append((f"💬 {s['title']}: Verlauf", f"{{{{ agent.{s['id']}.verlauf }}}}"))
            for q in s["questions"]:
                if q["type"] in A.FILE_TYPES:
                    continue
                icon = A.QUESTION_TYPES[q["type"]][0]
                chips.append((f"{icon} {q['label']}", f"{{{{ anzeige.{q['id']} }}}}"))
        for text, snippet in chips:
            chip = button(text)
            chip.setObjectName("VarChip")
            chip.setToolTip(f"Fügt {snippet} ein")
            chip.clicked.connect(lambda _=False, s=snippet: self._insert(s))
            self.chips.addWidget(chip)
        self._loading = False
        self._render_preview()

    def _insert(self, snippet: str):
        self.editor.insertPlainText(snippet)
        self.editor.setFocus()

    def _insert_default(self):
        if self.editor.toPlainText().strip() and QMessageBox.question(
                self, "Vorlage ersetzen?", "Der aktuelle Text wird durch die Standardvorlage ersetzt.") \
                != QMessageBox.Yes:
            return
        self.editor.setPlainText(A.default_prompt())

    def _on_text(self):
        if self._loading:
            return
        self.draft["prompt"] = self.editor.toPlainText()
        self.timer.start()
        self.changed.emit()

    def _render_preview(self):
        self.preview.setPlainText(A.preview_prompt(self.draft))


# ---------------------------------------------------------------------------
# Gliederung mit Drag & Drop


class OutlineTree(QTreeWidget):
    """Gliederung des Workflows. Schritte und Fragen lassen sich per Drag & Drop verschieben.

    Der Baum verschiebt selbst nichts: Er fragt ``plan_drop`` (Editor), ob und wohin das Element
    darf, und meldet den Wunsch über ``move_requested``. Der Editor ändert den Entwurf und baut den
    Baum neu auf – so bleiben Entwurf und Anzeige immer gleich.
    """

    move_requested = Signal(str, str, str)  # Quelle, Ziel, Position: above | below | on

    POSITIONS = {
        QAbstractItemView.AboveItem: "above",
        QAbstractItemView.BelowItem: "below",
        QAbstractItemView.OnItem: "on",
    }

    def __init__(self):
        super().__init__()
        self.plan_drop = lambda src, target, pos: None
        self.setDragEnabled(True)
        self.setAcceptDrops(True)
        self.setDropIndicatorShown(True)
        self.setDragDropMode(QAbstractItemView.InternalMove)
        self.setDefaultDropAction(Qt.MoveAction)

    def _drop_target(self, event) -> tuple[str, str, str] | None:
        items = self.selectedItems()
        target = self.itemAt(event.position().toPoint())
        pos = self.POSITIONS.get(self.dropIndicatorPosition())
        if not items or target is None or pos is None or target is items[0]:
            return None
        src, dst = items[0].data(0, Qt.UserRole), target.data(0, Qt.UserRole)
        return (src, dst, pos) if self.plan_drop(src, dst, pos) is not None else None

    def dragMoveEvent(self, event):
        super().dragMoveEvent(event)  # aktualisiert die Einfügemarke
        if self._drop_target(event):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event):
        drop = self._drop_target(event)
        event.setDropAction(Qt.IgnoreAction)  # Qt soll keine Elemente selbst verschieben
        event.accept()
        if drop:
            # Baum erst nach dem Drop-Ereignis neu aufbauen
            QTimer.singleShot(0, lambda: self.move_requested.emit(*drop))


# ---------------------------------------------------------------------------
# Editor-Seite


class WorkflowEditorPage(QWidget):
    saved = Signal(object)  # Path
    test_requested = Signal(object)  # Workflow
    leave = Signal()

    def __init__(self, settings: Settings, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("Page")
        self.settings = settings
        self.draft: dict = A.new_draft()
        self.source: Path | None = None
        self._saved_id = self.draft["id"]  # ID beim Öffnen/Speichern – Datei folgt Umbenennungen
        self.target_dir: Path = user_workflow_dir()
        self.categories: list[str] = []
        self.dirty = False
        self._current_key = "general"

        root = QVBoxLayout(self)
        root.setContentsMargins(32, 22, 32, 22)
        root.setSpacing(14)

        # Kopfzeile
        head = QHBoxLayout()
        head.setSpacing(12)
        back = button("←  Zurück", "ghost")
        back.clicked.connect(self.leave)
        head.addWidget(back)
        self.head_icon = label("", "H1")
        head.addWidget(self.head_icon)
        titles = QVBoxLayout()
        titles.setSpacing(0)
        self.head_title = ElideLabel("", "H2")
        self.head_sub = ElideLabel("", "Faint")
        titles.addWidget(self.head_title)
        titles.addWidget(self.head_sub)
        head.addLayout(titles, 1)
        self.status = label("", "ChipNeutral")
        head.addWidget(self.status)
        test = button("▶  Testen", tooltip="Workflow mit dem aktuellen Stand durchspielen")
        test.clicked.connect(self._test)
        head.addWidget(test)
        self.save_btn = button("Speichern", "primary")
        self.save_btn.setMinimumWidth(130)
        self.save_btn.clicked.connect(self.save)
        head.addWidget(self.save_btn)
        root.addLayout(head)

        self.banner = Banner("warning")
        root.addWidget(self.banner)

        body = QHBoxLayout()
        body.setSpacing(20)

        # Gliederung
        outline = Card(margins=14, spacing=10)
        outline.setMinimumWidth(200)
        outline.setMaximumWidth(300)
        outline.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding)
        self.outline = outline
        shadow(outline, blur=16, y=2, alpha=10)
        outline.body.addWidget(label("Aufbau", "H3"))
        self.tree = OutlineTree()
        self.tree.setObjectName("Outline")
        self.tree.setToolTip("Schritte und Fragen lassen sich mit der Maus verschieben")
        self.tree.plan_drop = self._plan_drop
        self.tree.move_requested.connect(self._drop)
        self.tree.setHeaderHidden(True)
        self.tree.setIndentation(18)
        self.tree.setExpandsOnDoubleClick(False)
        self.tree.currentItemChanged.connect(self._on_select)
        outline.body.addWidget(self.tree, 1)

        add_row = QHBoxLayout()
        add_step = button("＋ Schritt  ▾")
        add_step.setObjectName("MenuButton")
        step_menu = QMenu(add_step)
        step_menu.setToolTipsVisible(True)
        act = step_menu.addAction("📁   Schritt mit Fragen")
        act.setToolTip("Eine Seite mit Fragen im Workflow")
        act.triggered.connect(self._add_step)
        act = step_menu.addAction("💬   Agent-Fenster")
        act.setToolTip("Roher Output des KI-Agenten mit Eingabefeld – direkter Dialog mit dem Agenten")
        act.triggered.connect(self._add_agent_step)
        add_step.setMenu(step_menu)
        self.add_q = button("＋ Frage  ▾", "primary")
        self.add_q.setObjectName("MenuButton")
        menu = QMenu(self.add_q)
        menu.setToolTipsVisible(True)
        for key, (icon, name, desc) in A.QUESTION_TYPES.items():
            act = menu.addAction(f"{icon}   {name}")
            act.setToolTip(desc)
            act.triggered.connect(lambda _=False, k=key: self._add_question(k))
        self.add_q.setMenu(menu)
        add_row.addWidget(add_step)
        add_row.addWidget(self.add_q, 1)
        outline.body.addLayout(add_row)

        tools = QHBoxLayout()
        tools.setSpacing(4)
        self.up_btn = button("↑", "ghost", "Nach oben")
        self.down_btn = button("↓", "ghost", "Nach unten")
        self.dup_btn = button("⧉", "ghost", "Duplizieren")
        self.del_btn = button("🗑", "ghost", "Löschen")
        self.up_btn.clicked.connect(lambda: self._move(-1))
        self.down_btn.clicked.connect(lambda: self._move(1))
        self.dup_btn.clicked.connect(self._duplicate)
        self.del_btn.clicked.connect(self._delete)
        self.tools_label = label("Auswahl:", "Faint")
        tools.addWidget(self.tools_label)
        for b in (self.up_btn, self.down_btn, self.dup_btn, self.del_btn):
            b.setFixedWidth(40)
            tools.addWidget(b)
        tools.addStretch()
        outline.body.addLayout(tools)
        body.addWidget(outline)

        # Formulare
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)  # waagerecht nur bei sehr schmalem Fenster scrollbar
        self.stack = QStackedWidget()
        self.general = GeneralForm(settings)
        self.step_form = StepForm()
        self.question_form = QuestionForm()
        self.prompt_form = PromptForm()
        for f in (self.general, self.step_form, self.question_form, self.prompt_form):
            self.stack.addWidget(f)
            f.changed.connect(self._on_changed)
        self.general.location_changed.connect(self._on_location)
        self.stack.currentChanged.connect(self._fit_stack)
        host = QWidget()
        hl = QVBoxLayout(host)
        hl.setContentsMargins(0, 0, 10, 0)
        hl.addWidget(self.stack)
        hl.addStretch()
        self.scroll.setWidget(host)
        body.addWidget(self.scroll, 1)
        root.addLayout(body, 1)

        self.validate_timer = QTimer(self, singleShot=True, interval=400)
        self.validate_timer.timeout.connect(self._validate)
        self._fit_stack(0)  # nur das sichtbare Formular bestimmt die Mindestbreite

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._adapt()
        QTimer.singleShot(0, self._adapt)  # nach dem Anpassen der Unterwidgets erneut messen

    def showEvent(self, event):
        super().showEvent(event)
        QTimer.singleShot(0, self._adapt)

    def _adapt(self):
        """Responsiv: schmale Gliederung und Beschriftungen über den Feldern bei wenig Platz."""
        wide = self.width() >= 1000
        self.outline.setFixedWidth(300 if wide else 220 if self.width() >= 760 else 200)
        self.tools_label.setVisible(wide)
        adapt_forms(self.stack, self.scroll.viewport().width() < 600)

    def _fit_stack(self, index: int):
        for i in range(self.stack.count()):
            policy = QSizePolicy.Preferred if i == index else QSizePolicy.Ignored
            self.stack.widget(i).setSizePolicy(policy, policy)
        self.stack.adjustSize()
        QTimer.singleShot(0, self._adapt)

    # ---- Öffnen -------------------------------------------------------
    def set_categories(self, categories: list[str]):
        self.categories = categories

    def open_new(self, draft: dict | None = None, target_dir: Path | None = None):
        self.draft = draft or A.new_draft()
        self.source = None
        self._saved_id = self.draft["id"]
        self.target_dir = target_dir or user_workflow_dir()
        self._open()
        self.dirty = draft is not None  # Duplikat ist noch nicht gespeichert
        self._update_header()

    def open_file(self, path: Path):
        self.draft = A.load_draft(path)
        self.source = path
        self._saved_id = self.draft["id"]
        self.target_dir = path.parent
        self._open()

    def _open(self):
        self.dirty = False
        self._current_key = "general"
        self._rebuild_tree("general")
        self._update_header()
        self._validate()

    # ---- Gliederung -----------------------------------------------------
    def _rebuild_tree(self, select: str | None = None):
        self.tree.blockSignals(True)
        self.tree.clear()
        bold = QFont(self.font())
        bold.setWeight(QFont.DemiBold)
        fixed = Qt.ItemIsEnabled | Qt.ItemIsSelectable | Qt.ItemIsDropEnabled  # nicht ziehbar
        general = QTreeWidgetItem([f"⚙️   Allgemein"])
        general.setData(0, Qt.UserRole, "general")
        general.setFlags(fixed)
        self.tree.addTopLevelItem(general)
        for si, s in enumerate(self.draft["steps"]):
            item = QTreeWidgetItem([self._step_text(si, s)])
            item.setData(0, Qt.UserRole, f"step:{si}")
            item.setFont(0, bold)
            for qi, q in enumerate(s["questions"]):
                child = QTreeWidgetItem([self._question_text(q)])
                child.setData(0, Qt.UserRole, f"q:{si}:{qi}")
                item.addChild(child)
            self.tree.addTopLevelItem(item)
        prompt = QTreeWidgetItem(["🧩   Prompt-Vorlage"])
        prompt.setData(0, Qt.UserRole, "prompt")
        prompt.setFlags(fixed)
        self.tree.addTopLevelItem(prompt)
        self.tree.expandAll()
        self.tree.blockSignals(False)
        self._select(select or self._current_key)

    @staticmethod
    def _step_text(si: int, s: dict) -> str:
        cond = "  ⑂" if s.get("show_if") else ""
        icon = "💬 " if A.is_agent_step(s) else ""
        return f"{si + 1}.  {icon}{s['title'] or '(ohne Titel)'}{cond}"

    @staticmethod
    def _question_text(q: dict) -> str:
        icon = A.QUESTION_TYPES.get(q["type"], ("•",))[0]
        req = " *" if q.get("required") else ""
        cond = "  ⑂" if q.get("show_if") else ""
        return f"{icon}  {q['label'] or '(ohne Text)'}{req}{cond}"

    def _find_item(self, key: str) -> QTreeWidgetItem | None:
        it = self._iter_items()
        return next((i for i in it if i.data(0, Qt.UserRole) == key), None)

    def _iter_items(self):
        for i in range(self.tree.topLevelItemCount()):
            top = self.tree.topLevelItem(i)
            yield top
            for c in range(top.childCount()):
                yield top.child(c)

    def _select(self, key: str):
        item = self._find_item(key) or self.tree.topLevelItem(0)
        self.tree.setCurrentItem(item)
        self._on_select(item, None)

    def _parse(self, key: str):
        parts = key.split(":")
        if parts[0] == "step":
            return "step", int(parts[1]), None
        if parts[0] == "q":
            return "q", int(parts[1]), int(parts[2])
        return parts[0], None, None

    def _on_select(self, item, _prev):
        if item is None:
            return
        key = item.data(0, Qt.UserRole)
        self._current_key = key
        kind, si, qi = self._parse(key)
        if kind == "general":
            self.general.load(self.draft, self.categories, self.source,
                              self._locations(), self.target_dir)
            self.stack.setCurrentWidget(self.general)
        elif kind == "step":
            self.step_form.load(self.draft["steps"][si], self.draft, si + 1)
            self.stack.setCurrentWidget(self.step_form)
        elif kind == "q":
            self.question_form.load(self.draft["steps"][si]["questions"][qi], self.draft)
            self.stack.setCurrentWidget(self.question_form)
        else:
            self.prompt_form.load(self.draft)
            self.stack.setCurrentWidget(self.prompt_form)
        movable = kind in ("step", "q")
        for b in (self.up_btn, self.down_btn, self.dup_btn, self.del_btn):
            b.setEnabled(movable)
        QTimer.singleShot(0, lambda: self.scroll.verticalScrollBar().setValue(0))

    # ---- Struktur ändern ------------------------------------------------
    def _current_step_index(self) -> int:
        kind, si, _ = self._parse(self._current_key)
        if kind in ("step", "q"):
            return si
        return len(self.draft["steps"]) - 1

    def _add_step(self):
        step = A.new_step(self.draft)
        idx = self._current_step_index() + 1
        self.draft["steps"].insert(idx, step)
        self._structure_changed(f"step:{idx}")

    def _add_agent_step(self):
        step = A.new_agent_step(self.draft)
        idx = self._current_step_index() + 1
        self.draft["steps"].insert(idx, step)
        self._structure_changed(f"step:{idx}")

    def _add_question(self, qtype: str):
        if not self.draft["steps"]:
            self.draft["steps"].append(A.new_step(self.draft))
        si = max(0, self._current_step_index())
        step = self.draft["steps"][si]
        if A.is_agent_step(step):
            QMessageBox.information(self, "Agent-Fenster", "Ein Agent-Fenster enthält keine Fragen. Füge über "
                                    "„＋ Schritt“ einen Schritt mit Fragen hinzu.")
            return
        q = A.new_question(self.draft, qtype, step)
        kind, _, qi = self._parse(self._current_key)
        pos = qi + 1 if kind == "q" else len(step["questions"])
        step["questions"].insert(pos, q)
        self._structure_changed(f"q:{si}:{pos}")

    def _move(self, delta: int):
        kind, si, qi = self._parse(self._current_key)
        steps = self.draft["steps"]
        if kind == "step":
            t = si + delta
            if 0 <= t < len(steps):
                steps[si], steps[t] = steps[t], steps[si]
                self._structure_changed(f"step:{t}")
        elif kind == "q":
            qs = steps[si]["questions"]
            t = qi + delta
            if 0 <= t < len(qs):
                qs[qi], qs[t] = qs[t], qs[qi]
                self._structure_changed(f"q:{si}:{t}")
            elif t < 0 and si > 0 and not A.is_agent_step(steps[si - 1]):  # in den vorherigen Schritt
                steps[si - 1]["questions"].append(qs.pop(qi))
                self._structure_changed(f"q:{si - 1}:{len(steps[si - 1]['questions']) - 1}")
            elif t >= len(qs) and si < len(steps) - 1 and not A.is_agent_step(steps[si + 1]):  # nächster Schritt
                steps[si + 1]["questions"].insert(0, qs.pop(qi))
                self._structure_changed(f"q:{si + 1}:0")

    def _plan_drop(self, src: str, target: str, pos: str) -> tuple | None:
        """Ziel einer Drag-&-Drop-Verschiebung oder ``None``, wenn dort nicht erlaubt.

        Schritt → ``("step", neuer_index)``; Frage → ``("q", schritt, neuer_index)`` (Indizes nach dem
        Herausnehmen der Quelle).
        """
        steps = self.draft["steps"]
        kind, si, qi = self._parse(src)
        tkind, ti, tq = self._parse(target)
        if kind == "step":
            if tkind == "general":
                dest = 0
            elif tkind == "prompt":
                dest = len(steps)
            elif tkind == "q":  # auf eine Frage gezogen: vor bzw. hinter deren Schritt
                dest = ti + 1 if si < ti else ti
            elif pos == "above":
                dest = ti
            elif pos == "below":
                dest = ti + 1
            else:  # auf den Schritt: dessen Platz einnehmen
                dest = ti + 1 if si < ti else ti
            if dest > si:
                dest -= 1
            return None if dest == si else ("step", dest)
        if kind != "q":
            return None
        if tkind == "step":
            if pos == "above":  # oberhalb eines Schritts = ans Ende des vorherigen Schritts
                ti -= 1
                if ti < 0:
                    return None
                index = len(steps[ti]["questions"])
            elif pos == "below" and steps[ti]["questions"]:
                index = 0  # direkt unter der Schritt-Überschrift
            else:
                index = len(steps[ti]["questions"])
        elif tkind == "q":
            index = tq if pos == "above" else tq + 1
        else:
            return None
        if A.is_agent_step(steps[ti]):
            return None
        if ti == si and index > qi:
            index -= 1
        return None if (ti, index) == (si, qi) else ("q", ti, index)

    def _drop(self, src: str, target: str, pos: str):
        plan = self._plan_drop(src, target, pos)
        if plan is None:
            return
        kind, si, qi = self._parse(src)
        steps = self.draft["steps"]
        if plan[0] == "step":
            steps.insert(plan[1], steps.pop(si))
            self._structure_changed(f"step:{plan[1]}")
        else:
            _, ti, index = plan
            steps[ti]["questions"].insert(index, steps[si]["questions"].pop(qi))
            self._structure_changed(f"q:{ti}:{index}")

    def _duplicate(self):
        kind, si, qi = self._parse(self._current_key)
        if kind == "step":
            step = copy.deepcopy(self.draft["steps"][si])
            step["title"] += " (Kopie)"
            step["id"] = A.unique_id(step["id"], [s["id"] for s in self.draft["steps"]])
            taken = A.question_ids(self.draft)
            for q in step["questions"]:
                q["id"] = A.unique_id(q["id"], taken)
                taken.append(q["id"])
            self.draft["steps"].insert(si + 1, step)
            self._structure_changed(f"step:{si + 1}")
        elif kind == "q":
            q = copy.deepcopy(self.draft["steps"][si]["questions"][qi])
            q["label"] += " (Kopie)"
            q["id"] = A.unique_id(q["id"], A.question_ids(self.draft))
            self.draft["steps"][si]["questions"].insert(qi + 1, q)
            self._structure_changed(f"q:{si}:{qi + 1}")

    def _delete(self):
        kind, si, qi = self._parse(self._current_key)
        if kind == "step":
            step = self.draft["steps"][si]
            ids = [q["id"] for q in step["questions"]]
            refs = [r for qid in ids for r in A.references(self.draft, qid)]
            text = f"Schritt „{step['title']}“ mit {len(ids)} Frage(n) löschen?"
            if refs:
                text += "\n\nDie Fragen werden noch verwendet in:\n• " + "\n• ".join(dict.fromkeys(refs))
            if QMessageBox.question(self, "Schritt löschen", text) != QMessageBox.Yes:
                return
            del self.draft["steps"][si]
            for qid in ids:
                A.remove_condition_references(self.draft, qid)
            self._structure_changed(f"step:{max(0, si - 1)}" if self.draft["steps"] else "general")
        elif kind == "q":
            q = self.draft["steps"][si]["questions"][qi]
            refs = A.references(self.draft, q["id"])
            text = f"Frage „{q['label']}“ löschen?"
            if refs:
                text += ("\n\nSie wird noch verwendet in:\n• " + "\n• ".join(refs)
                         + "\n\nBedingungen, die sich darauf beziehen, werden entfernt.")
            if QMessageBox.question(self, "Frage löschen", text) != QMessageBox.Yes:
                return
            del self.draft["steps"][si]["questions"][qi]
            A.remove_condition_references(self.draft, q["id"])
            remaining = len(self.draft["steps"][si]["questions"])
            self._structure_changed(f"q:{si}:{min(qi, remaining - 1)}" if remaining else f"step:{si}")

    def _structure_changed(self, select: str):
        self._mark_dirty()
        self._rebuild_tree(select)

    # ---- Änderungen ----------------------------------------------------
    def _on_changed(self):
        self._mark_dirty()
        item = self.tree.currentItem()
        kind, si, qi = self._parse(self._current_key)
        if item is not None:
            if kind == "step":
                item.setText(0, self._step_text(si, self.draft["steps"][si]))
            elif kind == "q":
                item.setText(0, self._question_text(self.draft["steps"][si]["questions"][qi]))
        self._update_header()

    def _on_location(self, path: Path):
        if path:
            self.target_dir = path
            if self.source is None:  # relative feste Dateien gelten ab dem neuen Ordner
                self.general.fixed_files.rebase(path)
            self._update_header()

    def _mark_dirty(self):
        self.dirty = True
        self._update_header()
        self.validate_timer.start()

    def _update_header(self):
        self.head_icon.setText(self.draft.get("icon") or "🤖")
        self.head_title.setText(self.draft.get("name") or "(ohne Namen)")
        where = self.source or (self.target_dir / f"{self.draft.get('id') or '…'}.yaml")
        folder = "Meine Workflows" if where.parent == user_workflow_dir() else where.parent.name
        state = "Neu – noch nicht gespeichert" if self.source is None else "Gespeichert"
        if self.dirty and self.source is not None:
            state = "● Ungespeicherte Änderungen"
        name = where.name
        if self.source is not None and self.draft.get("id") != self._saved_id and self.source.stem == self._saved_id:
            name += f" → {self.draft.get('id') or '…'}{self.source.suffix}"  # wird beim Speichern umbenannt
        self.head_sub.setText(f"{state}  ·  {folder} › {name}")
        self.head_sub.setToolTip(str(where))

    def _validate(self) -> list[str]:
        _, errors = A.validate_draft(self.draft)
        if errors:
            shown = errors[:6] + ([f"… und {len(errors) - 6} weitere"] if len(errors) > 6 else [])
            self.banner.show_message("warning", "Noch nicht fertig:\n" + "\n".join(f"• {e}" for e in shown))
            self.status.setText(f"⚠️  {len(errors)} Hinweis{'e' if len(errors) > 1 else ''}")
        else:
            self.banner.show_message("warning", "")
            self.status.setText("✅  Bereit")
        return errors

    # ---- Speichern / Testen --------------------------------------------
    def save(self) -> bool:
        errors = self._validate()
        if errors:
            self.banner.show_message("error", "Speichern nicht möglich:\n" + "\n".join(f"• {e}" for e in errors))
            return False
        path = self.source or (self.target_dir / f"{self.draft['id']}.yaml")
        old_file = None
        if self.source is not None and self.draft["id"] != self._saved_id \
                and self.source.stem == self._saved_id:
            # Umbenannt: Datei folgt der neuen ID (sofern der Dateiname bisher der ID entsprach)
            taken = {p.stem for p in self.source.parent.glob("*.y*ml") if p != self.source}
            if self.draft["id"] in taken:
                self.draft["id"] = A.unique_id(self.draft["id"], taken)
                if self._current_key == "general":
                    self.general.load(self.draft, self.categories, self.source, self._locations(), self.target_dir)
            path = self.source.with_name(f"{self.draft['id']}{self.source.suffix}")
            old_file = self.source
        if self.source is None and path.exists():
            if QMessageBox.question(self, "Datei existiert bereits",
                                    f"{path.name} gibt es schon. Überschreiben?") != QMessageBox.Yes:
                return False
        try:
            A.save_draft(self.draft, path)
            if old_file is not None and old_file != path:
                old_file.unlink(missing_ok=True)
        except OSError as exc:
            self.banner.show_message("error", f"Speichern fehlgeschlagen: {exc}")
            return False
        self.source = path
        self._saved_id = self.draft["id"]
        self.dirty = False
        self._update_header()
        self.banner.show_message("success", f"Gespeichert: {path}")
        if self._current_key == "general":
            self._select("general")
        self.saved.emit(path)
        return True

    def _test(self):
        wf, errors = A.validate_draft(self.draft)
        if errors:
            self._validate()
            return
        # Relative feste Dateien gelten ab dem Ordner der Workflow-Datei
        wf.source = self.source or (self.target_dir / f"{self.draft['id']}.yaml")
        self.test_requested.emit(wf)

    def confirm_leave(self) -> bool:
        if not self.dirty:
            return True
        box = QMessageBox(self)
        box.setWindowTitle("Ungespeicherte Änderungen")
        box.setText(f"Änderungen an „{self.draft.get('name')}“ speichern?")
        box.setStandardButtons(QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel)
        box.setButtonText(QMessageBox.Save, "Speichern")
        box.setButtonText(QMessageBox.Discard, "Verwerfen")
        box.setButtonText(QMessageBox.Cancel, "Abbrechen")
        answer = box.exec()
        if answer == QMessageBox.Save:
            return self.save()
        if answer == QMessageBox.Discard:
            self.dirty = False
            return True
        return False

    # ---- Hilfen ------------------------------------------------------------
    def _locations(self) -> list[tuple[str, Path]]:
        locs = [("Meine Workflows (lokal)", user_workflow_dir())]
        locs += [(f"📁 {p}", Path(p)) for p in self.settings.workflow_dirs if p.strip()]
        return locs

