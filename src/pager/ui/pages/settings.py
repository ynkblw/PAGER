"""Einstellungen: Workflows verwalten, Übergabe (Copilot Chat / KI-Agent über ACP / CLI), Ablage."""

from __future__ import annotations

import shlex
import sys

from PySide6.QtCore import Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QGuiApplication, QPixmap
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QFileDialog, QFormLayout, QFrame, QHBoxLayout, QLabel, QLineEdit,
    QListWidget,
    QListWidgetItem, QPlainTextEdit, QScrollArea, QSizePolicy, QSpinBox, QVBoxLayout, QWidget,
)

from pager.agent.profiles import split_command
from pager.config import BACKENDS, Settings, builtin_workflow_dir, user_workflow_dir
from pager.core import skills
from pager.core.workflow import Workflow
from pager.copilot import CopilotCliBackend
from pager.ui import devmode
from pager.ui.motion import ToggleSwitch
from pager.ui.theme import RESOURCES, C
from pager.ui.widgets.agent_setup import AgentSetupPanel
from pager.ui.widgets.common import (
    Banner, Card, FlexLabel, HelpButton, adapt_forms, button, hint, label, with_help,
)
from pager.ui.widgets.editor_widgets import FlowLayout
from pager.ui.widgets.setup_assistant import SetupAssistant

MODEL_SUGGESTIONS = ["", "auto"]  # weitere Modell-IDs je nach Freigabe in eurer Copilot-Policy


MODE_HELP = (
    "<b>Copilot Chat</b><br>PAGER kopiert den fertigen Prompt in die Zwischenablage und öffnet Copilot Chat. "
    "Die Antwort fügst du danach wieder in PAGER ein. Funktioniert überall, wo Copilot Chat verfügbar ist.<br><br>"
    "<b>KI-Agent über ACP</b><br>PAGER spricht über das Agent Client Protocol direkt mit einem KI-Agenten "
    "(Claude Code, später die GitHub Copilot CLI). Antworten erscheinen live, Agent-Fenster in Workflows zeigen "
    "den Output und erlauben direkte Nachrichten.<br><br>"
    "<b>Copilot CLI (alt)</b><br>Einzelaufruf „copilot -p …“ ohne ACP: kein Agent-Fenster, keine Rückfragen.<br><br>"
    "<b>Demo-Modus</b><br>Antworten und Agent-Fenster werden simuliert, es wird keine KI aufgerufen.")
SKILLS_HELP = (
    "Skills erweitern den KI-Agenten um eigenes Wissen und Abläufe. PAGER durchsucht den gewählten Ordner samt "
    "Unterordnern und gibt die Skills dem Agenten bei jedem Lauf mit.<br><br>"
    "<b>Aufbau:</b> je Skill ein Ordner mit einer <code>SKILL.md</code> – oder eine einzelne .md-Datei, die mit "
    "einem YAML-Kopf beginnt (<code>---</code>, <code>name</code>, <code>description</code>, <code>---</code>).<br><br>"
    "Gilt für „KI-Agent über ACP“ (Claude Code, GitHub Copilot CLI).")
LESSONS_HELP = (
    "Der Agent ruft bei jeder Aufgabe passende Lessons aus der Bibliothek ab und meldet deine Korrekturen als "
    "Entwurf (Seitenleiste → Lessons Learned). Erst nach deiner Bestätigung nutzt er sie.<br><br>"
    "PAGER bindet dafür den MCP-Server „lessons“ und den Skill „lessons-learned“ automatisch ein – unter "
    "„MCP-Server“ ist nichts einzutragen. Gilt für „KI-Agent über ACP“ und ab der nächsten Agent-Sitzung.")
DEV_HELP = (
    "Blendet ein:<br>• ein Protokoll bei jedem Vorgang<br>• die Prompt-Vorschau auf der Überprüfungsseite<br>"
    "• die ACP-Rohdaten im Agent-Fenster<br>• die Auswahl der Freigaben<br>• die Wahl des KI-Agenten im "
    "Einrichtungsassistenten<br><br>Wird sofort übernommen.")


class SettingsPage(QWidget):
    saved = Signal()
    intro_requested = Signal()  # Einführung (Einrichtung + erster Workflow-Durchlauf)
    new_workflow = Signal()
    edit_workflow = Signal(object)  # Workflow
    duplicate_workflow = Signal(object)
    delete_workflow = Signal(object)
    import_workflow = Signal()

    def __init__(self, settings: Settings, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("Page")
        self.settings = settings
        self._workflows: dict[str, Workflow] = {}

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        outer.addWidget(scroll)
        content = QWidget()
        scroll.setWidget(content)
        root = QVBoxLayout(content)
        root.setContentsMargins(40, 36, 40, 36)
        root.setSpacing(18)

        root.addWidget(label("Einstellungen", "H1"))

        # ---- Einrichtung & Einführung ------------------------------------
        hero = QFrame()
        hero.setObjectName("SetupHero")
        hl = QHBoxLayout(hero)
        hl.setContentsMargins(26, 22, 26, 22)
        hl.setSpacing(20)
        icon = QLabel()
        pix = QPixmap(str(RESOURCES / "app-icon.png"))
        if not pix.isNull():
            ratio = self.devicePixelRatioF()
            pix = pix.scaledToWidth(int(64 * ratio), Qt.SmoothTransformation)
            pix.setDevicePixelRatio(ratio)
            icon.setPixmap(pix)
        hl.addWidget(icon, 0, Qt.AlignTop)
        texts = QVBoxLayout()
        texts.setSpacing(3)
        texts.addWidget(label("PAGER einrichten", "H2"))
        self.hero_text = label("", "Muted", wrap=True)
        texts.addWidget(self.hero_text)
        texts.addSpacing(10)
        hero_buttons = QWidget()
        flow = FlowLayout(hero_buttons, spacing=10)
        self.intro_btn = button("Einführung starten", "large")
        self.intro_btn.setToolTip("Schritt für Schritt: einrichten und den ersten Workflow gemeinsam durchspielen")
        self.intro_btn.clicked.connect(self.intro_requested)
        self.setup_btn = button("Nur Verbindung einrichten")
        self.setup_btn.clicked.connect(self.open_assistant)
        flow.addWidget(self.intro_btn)
        flow.addWidget(self.setup_btn)
        texts.addWidget(hero_buttons)
        hl.addLayout(texts, 1)
        root.addWidget(hero)

        # ---- Workflows -------------------------------------------------
        wfc = Card()
        head = QHBoxLayout()
        titles = QVBoxLayout()
        titles.setSpacing(2)
        titles.addWidget(label("Workflows", "H2"))
        titles.addWidget(label("Eigene Workflows anlegen und pflegen.", "Muted", wrap=True))
        head.addLayout(titles, 1)
        new_btn = button("＋  Neuer Workflow", "primary")
        new_btn.clicked.connect(self.new_workflow)
        head.addWidget(new_btn, 0, Qt.AlignTop)
        wfc.body.addLayout(head)
        self.wf_list = QListWidget()
        self.wf_list.setObjectName("WorkflowList")
        self.wf_list.setMinimumHeight(190)
        self.wf_list.itemDoubleClicked.connect(lambda _: self._emit_selected(self.edit_workflow))
        self.wf_list.itemSelectionChanged.connect(self._update_wf_buttons)
        wfc.body.addWidget(self.wf_list)
        self.wf_empty = label("Noch keine eigenen Workflows.", "Muted", wrap=True)
        wfc.body.addWidget(self.wf_empty)
        row_host = QWidget()
        row = FlowLayout(row_host, spacing=8)  # bricht bei schmalem Fenster um
        self.wf_edit = button("✎  Bearbeiten")
        self.wf_dup = button("⧉  Duplizieren")
        self.wf_del = button("Löschen", "danger")
        imp = button("Importieren …")
        folder = button("📂  Ordner öffnen", "ghost")
        self.wf_edit.clicked.connect(lambda: self._emit_selected(self.edit_workflow))
        self.wf_dup.clicked.connect(lambda: self._emit_selected(self.duplicate_workflow))
        self.wf_del.clicked.connect(lambda: self._emit_selected(self.delete_workflow))
        imp.clicked.connect(self.import_workflow)
        folder.clicked.connect(self._open_wf_folder)
        for b in (self.wf_edit, self.wf_dup, imp, folder, self.wf_del):
            row.addWidget(b)
        wfc.body.addWidget(row_host)
        root.addWidget(wfc)

        # ---- Verbindung ---------------------------------------------------
        conn = Card()
        conn.body.addWidget(label("Verbindung zur KI", "H2"))
        form = self._form(conn)
        self.backend = QComboBox()
        for key, text in BACKENDS.items():
            self.backend.addItem(text, key)
        self.backend.currentIndexChanged.connect(self._update_mode)
        self.mode_hint = FlexLabel("", "Faint")
        mode_box = QWidget()
        ml = QVBoxLayout(mode_box)
        ml.setContentsMargins(0, 0, 0, 0)
        ml.setSpacing(4)
        ml.addWidget(self.backend)
        hint_row = QHBoxLayout()
        hint_row.setSpacing(6)
        hint_row.addWidget(self.mode_hint)
        hint_row.addWidget(HelpButton(MODE_HELP, "Übergabe-Modi"), 0, Qt.AlignTop)
        hint_row.addStretch(1)
        ml.addLayout(hint_row)
        mode_box.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        form.addRow("Übergabe", mode_box)

        self.host = QLineEdit()
        self.host.setPlaceholderText("https://<instanz>.ghe.com")
        self.host.textChanged.connect(self._update_chat_placeholder)
        form.addRow("GHE-Adresse", self._with_hint(self.host, "Leer = github.com"))

        chat_row = QWidget()
        cr = QHBoxLayout(chat_row)
        cr.setContentsMargins(0, 0, 0, 0)
        self.chat_url = QLineEdit()
        cr.addWidget(self.chat_url, 1)
        open_chat = button("↗ Öffnen", tooltip="Chat-Adresse im Browser öffnen")
        open_chat.clicked.connect(self._open_chat)
        cr.addWidget(open_chat)
        form.addRow("Copilot Chat", self._with_hint(
            chat_row, "Öffnet sich nach dem Kopieren des Prompts.",
            "Diese Seite öffnet PAGER, nachdem der Prompt in die Zwischenablage kopiert wurde. "
            "Leer = <GHE-Adresse>/copilot."))

        # Copilot CLI – nur sichtbar, wenn ausgewählt
        self.cli_box = QWidget()
        cli = QVBoxLayout(self.cli_box)
        cli.setContentsMargins(0, 8, 0, 0)
        cli.setSpacing(12)
        cli.addWidget(label("Copilot CLI", "H3"))
        cli_form = QFormLayout()
        cli_form.setLabelAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        cli_form.setHorizontalSpacing(24)
        cli_form.setVerticalSpacing(12)
        cli.addLayout(cli_form)
        self.exe = QLineEdit()
        self.exe.setPlaceholderText("leer = automatisch suchen (copilot im PATH)")
        self._add_row(cli_form, "Programm", self._with_browse(self.exe, file=True))
        self.model = QComboBox()
        self.model.setEditable(True)
        self.model.addItems(MODEL_SUGGESTIONS)
        self.model.lineEdit().setPlaceholderText("leer = Copilot-Standard")
        self.model.setMinimumWidth(280)
        self._add_row(cli_form, "Modell", self.model)
        self.extra_args = QLineEdit()
        self._add_row(cli_form, "Parameter", self._with_hint(self.extra_args, "z. B. --deny-tool=shell"))
        self.timeout = QSpinBox()
        self.timeout.setRange(1, 240)
        self.timeout.setSuffix(" min")
        self.timeout.setMaximumWidth(140)
        self._add_row(cli_form, "Zeitlimit", self.timeout)
        devmode.mark(self.timeout, cli_form.labelForField(self.timeout))
        # Maximale Laufzeit nur im Entwicklermodus
        devmode.bind(self, lambda on: cli_form.setRowVisible(self.timeout, on))
        row = QHBoxLayout()
        self.test_btn = button("Verbindung testen")
        self.test_btn.clicked.connect(self._test)
        self.login_btn = button("Bei Copilot anmelden …")
        self.login_btn.clicked.connect(self._login)
        row.addWidget(self.test_btn)
        row.addWidget(self.login_btn)
        row.addStretch()
        cli.addLayout(row)
        conn.body.addWidget(self.cli_box)

        # KI-Agent über ACP – nur sichtbar, wenn ausgewählt
        self.agent_panel = AgentSetupPanel(settings, self._apply_connection)
        conn.body.addWidget(self.agent_panel)
        self.conn_banner = Banner()
        conn.body.addWidget(self.conn_banner)
        root.addWidget(conn)

        # ---- Skills -----------------------------------------------------------
        sk = Card()
        sk.body.addWidget(with_help(label("Skills", "H2"), SKILLS_HELP, "Skills"))
        sk.body.addWidget(label("Eigenes Wissen und Abläufe für den Agenten.", "Muted", wrap=True))
        form = self._form(sk)
        self.skills_dir = QLineEdit()
        self.skills_dir.setPlaceholderText("leer = keine Skills")
        self.skills_dir.editingFinished.connect(self._skills_dir_changed)
        form.addRow("Skill-Ordner", self._with_browse(self.skills_dir, on_pick=self._skills_dir_changed))
        self.skill_list = QListWidget()
        self.skill_list.setObjectName("WorkflowList")
        self.skill_list.setMinimumHeight(120)
        sk.body.addWidget(self.skill_list)
        self.skill_info = label("", "Faint", wrap=True)
        sk.body.addWidget(self.skill_info)
        row = QHBoxLayout()
        rescan = button("↻  Neu einlesen")
        rescan.setToolTip("Ordner erneut durchsuchen (geschieht auch beim Start von PAGER)")
        rescan.clicked.connect(self._rescan_skills)
        open_sk = button("📂  Ordner öffnen", "ghost")
        open_sk.clicked.connect(self._open_skills_folder)
        row.addWidget(rescan)
        row.addStretch()
        row.addWidget(open_sk)
        sk.body.addLayout(row)
        root.addWidget(sk)

        # ---- Lessons Learned ------------------------------------------------
        les = Card()
        row = QHBoxLayout()
        row.setSpacing(16)
        texts = QVBoxLayout()
        texts.setSpacing(3)
        texts.addWidget(with_help(label("Lessons Learned", "H2"), LESSONS_HELP, "Lessons Learned"))
        texts.addWidget(label("Der Agent lernt aus deinen Korrekturen.", "Muted", wrap=True))
        row.addLayout(texts, 1)
        self.lessons_switch = ToggleSwitch()
        self.lessons_switch.setToolTip("Wird mit „Speichern“ übernommen und gilt ab der nächsten Agent-Sitzung")
        row.addWidget(self.lessons_switch, 0, Qt.AlignVCenter)
        les.body.addLayout(row)
        root.addWidget(les)

        # ---- Ablage -----------------------------------------------------------
        store = Card()
        store.body.addWidget(label("Ablage", "H2"))
        form = self._form(store)
        self.wf_dirs = QPlainTextEdit()
        self.wf_dirs.setPlaceholderText(r"Ein Ordner pro Zeile, z. B. \\server\freigabe\PAGER")
        self.wf_dirs.setFixedHeight(80)
        form.addRow("Geteilte Ordner", self._with_hint(self.wf_dirs, "Weitere Workflow-Ordner, z. B. ein Team-Laufwerk."))
        self.runs_dir = QLineEdit()
        self.runs_dir.setPlaceholderText(str(Settings().runs_path))
        form.addRow("Verlauf", self._with_hint(
            self._with_browse(self.runs_dir), "Hier landen alle Läufe.",
            "Je Lauf ein Ordner mit dem Prompt (AUFTRAG.md), Kopien der Unterlagen, den Ergebnissen und "
            f"den Verläufen der Agent-Fenster.\n\nEinstellungen: {Settings.file()}"))
        self.show_examples = QCheckBox("Mitgelieferte Beispiel-Workflows anzeigen")
        self.show_examples.setToolTip(str(builtin_workflow_dir()))
        form.addRow("Beispiele", self.show_examples)
        root.addWidget(store)

        # ---- Entwicklermodus ---------------------------------------------------
        dev = Card()
        dev.setObjectName("DevCard")  # lila Rahmen: Erkennungsfarbe des Entwicklermodus
        row = QHBoxLayout()
        row.setSpacing(16)
        texts = QVBoxLayout()
        texts.setSpacing(3)
        dev_title = label("Entwicklermodus", "H2")
        devmode.mark(dev_title)
        texts.addWidget(with_help(dev_title, DEV_HELP, "Entwicklermodus"))
        texts.addWidget(label("Technische Details einblenden.", "Muted", wrap=True))
        row.addLayout(texts, 1)
        self.dev_switch = ToggleSwitch(accent=C["dev"])
        self.dev_switch.setToolTip("Wird sofort übernommen")
        self.dev_switch.toggled.connect(self._toggle_devmode)
        row.addWidget(self.dev_switch, 0, Qt.AlignVCenter)
        dev.body.addLayout(row)
        root.addWidget(dev)

        foot = QHBoxLayout()
        self.save_banner = Banner()
        foot.addWidget(self.save_banner, 1)
        save = button("Speichern", "primary")
        save.setMinimumWidth(140)
        save.clicked.connect(self.save)
        foot.addWidget(save, 0, Qt.AlignTop)
        root.addLayout(foot)
        root.addStretch()

        self.load()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        adapt_forms(self, self.width() < 820)  # schmal: Beschriftung über dem Feld

    # ---- Workflows ---------------------------------------------------
    def set_workflows(self, workflows: list[Workflow]):
        self.wf_list.clear()
        for wf in workflows:
            n = len(wf.questions)
            extra = f"  ·  💬 {len(wf.agent_steps)} Agent-Fenster" if wf.has_agent_steps else ""
            builtin = wf.source and wf.source.parent.resolve() == builtin_workflow_dir().resolve()
            item = QListWidgetItem(f"{wf.icon}   {wf.name}      ·  {wf.category}  ·  {n} Fragen{extra}"
                                   + ("  ·  Beispiel" if builtin else ""))
            item.setData(Qt.UserRole, wf.id)
            item.setToolTip(str(wf.source))
            self.wf_list.addItem(item)
        self._workflows = {wf.id: wf for wf in workflows}
        self.wf_list.setVisible(bool(workflows))
        self.wf_empty.setVisible(not workflows)
        self._update_wf_buttons()

    def _selected_workflow(self) -> Workflow | None:
        item = self.wf_list.currentItem()
        return self._workflows.get(item.data(Qt.UserRole)) if item and item.isSelected() else None

    def _emit_selected(self, signal):
        if wf := self._selected_workflow():
            signal.emit(wf)

    def _update_wf_buttons(self):
        has = self._selected_workflow() is not None
        for b in (self.wf_edit, self.wf_dup, self.wf_del):
            b.setEnabled(has)

    def _open_wf_folder(self):
        wf = self._selected_workflow()
        folder = wf.source.parent if wf and wf.source else user_workflow_dir()
        folder.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))

    # ---- Skills ----------------------------------------------------------
    def show_skills(self):
        """Zeigt die zuletzt eingelesenen Skills (siehe ``pager.core.skills``)."""
        self.skill_list.clear()
        for skill in skills.builtin():  # immer dabei
            item = QListWidgetItem(f"📘   {skill.name}      ·  mitgeliefert")
            item.setToolTip(skill.description)
            self.skill_list.addItem(item)
        found = skills.current()
        for skill in found:
            text = f"🧠   {skill.name}"
            if skill.description:
                desc = skill.description if len(skill.description) <= 110 else skill.description[:109] + "…"
                text += f"      ·  {desc}"
            item = QListWidgetItem(text)
            item.setToolTip(f"{skill.description}\n\n{skill.path}".strip())
            self.skill_list.addItem(item)
        self.skill_list.setVisible(self.skill_list.count() > 0)
        notes = skills.notes()
        if found:
            info = f"{len(found)} Skill{'s' if len(found) != 1 else ''} gefunden."
        elif self.skills_dir.text().strip():
            info = "Keine Skills gefunden (Aufbau siehe „?“ bei Skills)."
        else:
            info = "Kein Skill-Ordner gewählt."
        self.skill_info.setText("\n".join([info, *notes]))

    def _rescan_skills(self):
        skills.refresh(self.skills_dir.text().strip())
        self.show_skills()

    def _skills_dir_changed(self):
        """Neuer Skill-Ordner: sofort einlesen und übernehmen (ohne „Speichern“)."""
        folder = self.skills_dir.text().strip()
        self._rescan_skills()
        if folder == self.settings.skills_dir:
            return
        self.settings.skills_dir = folder
        try:
            self.settings.save()
        except OSError as exc:
            self.save_banner.show_message("error", f"Skill-Ordner konnte nicht gespeichert werden: {exc}")

    def _open_skills_folder(self):
        path = self.skills_dir.text().strip()
        if path:
            QDesktopServices.openUrl(QUrl.fromLocalFile(path))

    # ---- Helfer --------------------------------------------------------
    @staticmethod
    def _form(card: Card) -> QFormLayout:
        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        form.setHorizontalSpacing(24)
        form.setVerticalSpacing(12)
        form.setFieldGrowthPolicy(QFormLayout.ExpandingFieldsGrow)
        card.body.addLayout(form)
        add_row = form.addRow

        def fixed_width_row(text, widget):
            lbl = label(text)
            lbl.setFixedWidth(150)
            add_row(lbl, widget)

        form.addRow = fixed_width_row
        return form

    @staticmethod
    def _with_hint(widget: QWidget, text: str, help_text: str = "") -> QWidget:
        box = QWidget()
        lay = QVBoxLayout(box)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)
        lay.addWidget(widget)
        lay.addWidget(hint(text, help_text))
        return box

    def _with_browse(self, edit: QLineEdit, file: bool = False, on_pick=None) -> QWidget:
        box = QWidget()
        lay = QHBoxLayout(box)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(edit, 1)
        btn = button("…", tooltip="Durchsuchen")
        btn.setFixedWidth(44)
        btn.setStyleSheet("padding: 6px 0;")

        def pick():
            if file:
                path, _ = QFileDialog.getOpenFileName(self, "Programm wählen", "",
                                                      "Programme (*.exe *.cmd *.bat);;Alle Dateien (*)")
            else:
                path = QFileDialog.getExistingDirectory(self, "Ordner wählen", edit.text().strip())
            if path:
                edit.setText(path)
                if on_pick:
                    on_pick()

        btn.clicked.connect(pick)
        lay.addWidget(btn)
        return box

    # ---- Laden / Speichern -------------------------------------------
    def load(self):
        s = self.settings
        self.backend.setCurrentIndex(max(0, self.backend.findData(s.backend)))
        self.host.setText(s.ghe_host)
        self.exe.setText(s.copilot_path)
        self.model.setCurrentText(s.model)
        self.chat_url.setText(s.chat_url)
        self.wf_dirs.setPlainText("\n".join(s.workflow_dirs))
        self.extra_args.setText(shlex.join(s.cli_extra_args))
        self.timeout.setValue(s.timeout_minutes)
        self.runs_dir.setText(s.runs_dir)
        self.show_examples.setChecked(s.show_examples)
        self.skills_dir.setText(s.skills_dir)
        self.lessons_switch.setChecked(s.lessons_enabled)
        self.dev_switch.blockSignals(True)
        self.dev_switch.setChecked(s.developer_mode)
        self.dev_switch.blockSignals(False)
        self._update_hero()
        self.agent_panel.load()
        self.timeout.setValue(s.timeout_minutes)
        self.conn_banner.show_message("info", "")
        self.save_banner.show_message("info", "")
        self._update_mode()
        self._update_chat_placeholder()

    def _apply(self) -> bool:
        try:
            extra = split_command(self.extra_args.text())
        except ValueError as exc:
            self.save_banner.show_message("error", f"CLI-Parameter ungültig: {exc}")
            return False
        s = self.settings
        if error := self.agent_panel.apply(s):
            self.save_banner.show_message("error", error)
            return False
        self._apply_connection(s)
        if s.backend == "copilot-cli":
            s.copilot_path = self.exe.text().strip()
        s.model = self.model.currentText().strip()
        s.chat_url = self.chat_url.text().strip()
        s.workflow_dirs = [l.strip() for l in self.wf_dirs.toPlainText().splitlines() if l.strip()]
        s.cli_extra_args = extra
        if s.backend == "copilot-cli":
            s.timeout_minutes = self.timeout.value()
        s.runs_dir = self.runs_dir.text().strip()
        s.show_examples = self.show_examples.isChecked()
        s.skills_dir = self.skills_dir.text().strip()
        s.lessons_enabled = self.lessons_switch.isChecked()
        return True

    def _apply_connection(self, s: Settings) -> None:
        """Übergabe-Modus und GHE-Adresse (auch für Prüfungen des Agent-Panels)."""
        s.backend = self.backend.currentData()
        s.ghe_host = self.host.text().strip().rstrip("/")

    def save(self):
        if not self._apply():
            return
        try:
            self.settings.save()
        except OSError as exc:
            self.save_banner.show_message("error", f"Speichern fehlgeschlagen: {exc}")
            return
        self.save_banner.show_message("success", "Einstellungen gespeichert.")
        self.saved.emit()

    # ---- Einrichtungsassistent / Entwicklermodus -------------------------
    def _update_hero(self):
        s = self.settings
        if s.setup_done and s.backend == "acp":
            host = s.ghe_host.split("//")[-1] or "github.com"
            self.hero_text.setText(f"Eingerichtet: {s.backend_label} · {host}")
            self.setup_btn.setText("Verbindung erneut einrichten …")
        else:
            self.hero_text.setText("Verbinden, testen und den ersten Workflow gemeinsam durchspielen.")
            self.setup_btn.setText("Nur Verbindung einrichten")
        self.intro_btn.setText("Einführung wiederholen" if s.intro_done else "Einführung starten")

    def open_assistant(self):
        dialog = SetupAssistant(self.settings, self.window())
        dialog.completed.connect(self._assistant_done)
        dialog.exec()
        dialog.deleteLater()

    def _assistant_done(self):
        try:
            self.settings.save()
        except OSError as exc:
            self.save_banner.show_message("error", f"Speichern fehlgeschlagen: {exc}")
            return
        self.load()
        self.save_banner.show_message("success", "Einrichtung abgeschlossen und gespeichert.")
        self.saved.emit()

    def _toggle_devmode(self, on: bool):
        """Entwicklermodus gilt sofort (ohne „Speichern“)."""
        self.settings.developer_mode = on
        try:
            self.settings.save()
        except OSError as exc:
            self.save_banner.show_message("error", f"Entwicklermodus konnte nicht gespeichert werden: {exc}")
        devmode.set_enabled(on)
        self.saved.emit()

    # ---- Übergabe ------------------------------------------------------
    MODE_HINTS = {
        "chat": "Prompt kopieren, in Copilot Chat einfügen, Antwort zurückholen.",
        "acp": "PAGER arbeitet direkt mit dem KI-Agenten.",
        "copilot-cli": "Veraltet – besser „KI-Agent über ACP“.",
        "demo": "Simulierte Antworten, ohne KI.",
    }

    def _update_mode(self):
        key = self.backend.currentData()
        self.mode_hint.setText(self.MODE_HINTS.get(key, ""))
        self.cli_box.setVisible(key == "copilot-cli")
        self.agent_panel.setVisible(key == "acp")

    def _update_chat_placeholder(self):
        host = self.host.text().strip().rstrip("/") or "https://github.com"
        self.chat_url.setPlaceholderText(f"{host}/copilot")

    def _open_chat(self):
        url = self.chat_url.text().strip() or self.chat_url.placeholderText()
        QDesktopServices.openUrl(QUrl(url))

    @staticmethod
    def _add_row(form: QFormLayout, text: str, widget: QWidget):
        lbl = label(text)
        lbl.setFixedWidth(150)
        form.addRow(lbl, widget)

    # ---- Aktionen ------------------------------------------------------
    def _test(self):
        if not self._apply():
            return
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            status = CopilotCliBackend(self.settings).check()
        finally:
            QApplication.restoreOverrideCursor()
        self.conn_banner.show_message("success" if status.ok else "error", status.message)

    def _login(self):
        if not self._apply():
            return
        cmd = CopilotCliBackend(self.settings).open_login()
        text = shlex.join(cmd)
        if sys.platform == "win32":
            self.conn_banner.show_message(
                "info", "Anmeldung im Konsolenfenster abschließen (Gerätecode im Browser bestätigen).")
        else:
            QGuiApplication.clipboard().setText(text)
            self.conn_banner.show_message(
                "info", f"Bitte im Terminal ausführen (in Zwischenablage kopiert):\n{text}")
