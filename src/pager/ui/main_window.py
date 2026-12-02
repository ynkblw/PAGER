"""Hauptfenster: Seitenleiste + Seitenstapel."""

from __future__ import annotations

import datetime as dt
import shutil
from dataclasses import asdict
import sqlite3
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QDialog, QFileDialog, QFrame, QHBoxLayout, QLabel, QMainWindow, QMessageBox, QPushButton,
    QVBoxLayout, QWidget,
)

from pager import __version__
from pager.agent.events import PERMISSION_POLICIES
from pager.config import Settings, builtin_workflow_dir, user_workflow_dir
from pager.core import authoring, skills
from pager.core.workflow import Workflow, WorkflowLoadError, load_workflow, load_workflows
from pager.core.prompting import prepare_prompt
from pager.lessons import default_store
from pager.core.workspace import RunWorkspace
from pager.ui.pages.chat import ChatPage
from pager.ui.pages.editor import WorkflowEditorPage
from pager.ui.pages.handoff import HandoffPage
from pager.ui.pages.history import HistoryPage
from pager.ui.pages.home import HomePage
from pager.ui.pages.lessons import LessonsPage
from pager.ui.pages.run import RunPage
from pager.ui.pages.settings import SettingsPage
from pager.ui.pages.wizard import WizardPage
from pager.ui import devmode
from pager.ui.motion import AnimatedStack, Pill
from pager.ui.icons import ICON_SIZE, symbol
from pager.ui.theme import C, app_icon, brand_logo, brand_wordmark
from pager.ui.widgets.common import label
from pager.ui.widgets.intro import IntroAssistant
from pager.ui.widgets.setup_assistant import SetupAssistant


class Sidebar(QFrame):
    """Seitenleiste: ATLAS-AI-Schriftzug, Navigation, unten Einstellungen und Verbindungsstatus.

    Bei schmalem Fenster wird sie kompakt (:meth:`set_compact`): nur Symbole, Texte als Tooltip."""

    WIDE, COMPACT = 232, 72

    def __init__(self):
        super().__init__()
        self.setObjectName("Sidebar")
        self.setFixedWidth(self.WIDE)
        self.compact = False
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 30, 14, 16)
        lay.setSpacing(3)
        self.lay = lay

        self.pill = Pill(self)  # Hervorhebung hinter dem gewählten Eintrag (blendet über)

        logo = QLabel()
        logo.setObjectName("Logo")
        logo.setAlignment(Qt.AlignCenter)
        logo.setPixmap(brand_logo(150, self.devicePixelRatioF()))
        logo.setToolTip(f"PAGER {__version__}")
        lay.addWidget(logo)
        self.small_logo = QLabel()  # kompakt: App-Symbol statt Schriftzug
        self.small_logo.setObjectName("Logo")
        self.small_logo.setAlignment(Qt.AlignCenter)
        ratio = self.devicePixelRatioF()
        pix = app_icon().pixmap(40, 40)
        self.small_logo.setPixmap(pix)
        self.small_logo.setToolTip(f"PAGER {__version__}")
        self.small_logo.hide()
        lay.addWidget(self.small_logo)
        self.logo_gap = QWidget()
        self.logo_gap.setFixedHeight(5)
        lay.addWidget(self.logo_gap)
        word = QLabel()  # „PAGER“ im Stil des Schriftzugs, kleiner und zentriert darunter
        word.setObjectName("Logo")
        word.setAlignment(Qt.AlignCenter)
        word.setPixmap(brand_wordmark(62, ratio))
        lay.addWidget(word)
        self.wide_logo = (logo, self.logo_gap, word)
        lay.addSpacing(28)

        self.group = QButtonGroup(self)
        self.buttons: dict[str, QPushButton] = {}

        self.texts: dict[str, str] = {}

        def nav(key: str, text: str, icon: str) -> QPushButton:
            self.texts[key] = text
            btn = QPushButton(f"  {text}")
            btn.setIcon(symbol(icon))
            btn.setIconSize(ICON_SIZE)
            btn.setObjectName("NavButton")
            btn.setCheckable(True)
            btn.setCursor(Qt.PointingHandCursor)
            btn.toggled.connect(lambda on, b=btn: on and self._follow(b))
            self.group.addButton(btn)
            self.buttons[key] = btn
            return btn

        lay.addWidget(nav("home", "Start", "house"))
        lay.addWidget(nav("history", "Verlauf", "clock"))
        lay.addWidget(nav("lessons", "Lessons Learned", "book"))
        # Zähler offener Entwürfe als Abzeichen an der Ecke des Symbols (wie bei App-Symbolen)
        self.lessons_badge = label("", "NavBadge")
        self.lessons_badge.setParent(self.buttons["lessons"])
        self.lessons_badge.setAlignment(Qt.AlignCenter)
        self.lessons_badge.setFixedHeight(15)
        self.lessons_badge.setMinimumWidth(15)
        self.lessons_badge.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.lessons_badge.hide()
        lay.addStretch()
        lay.addWidget(nav("chat", "Chat", "bubble"))
        lay.addWidget(nav("settings", "Einstellungen", "gear"))
        lay.addSpacing(10)

        box = QFrame()
        box.setObjectName("StatusBox")
        b = QVBoxLayout(box)
        b.setContentsMargins(12, 10, 12, 10)
        b.setSpacing(2)
        head = QHBoxLayout()
        head.setSpacing(7)
        self.status_dot = label("●")
        self.status_title = label("", "StatusTitle")
        head.addWidget(self.status_dot)
        head.addWidget(self.status_title, 1)
        b.addLayout(head)
        self.status_text = label("", "StatusText", wrap=True)
        b.addWidget(self.status_text)
        self.dev_badge = label("ENTWICKLERMODUS", "DevBadge")
        self.dev_badge.setToolTip("Protokolle, Prompt-Vorschau und Rohdaten sind eingeblendet "
                                  "(Einstellungen → Entwicklermodus).")
        b.addSpacing(4)
        b.addWidget(self.dev_badge, 0, Qt.AlignLeft)
        lay.addWidget(box)
        self.status_box = box
        self.compact_dot = label("●")  # kompakt: nur der Status-Punkt
        self.compact_dot.setAlignment(Qt.AlignCenter)
        self.compact_dot.hide()
        lay.addWidget(self.compact_dot)
        lay.addSpacing(8)
        version = label(f"PAGER {__version__}", "LogoSub")
        version.setAlignment(Qt.AlignCenter)
        lay.addWidget(version)
        self.version = version
        devmode.bind(self, self.dev_badge.setVisible)

    def set_compact(self, on: bool) -> None:
        """Kompakte Seitenleiste für schmale Fenster: nur Symbole, Texte als Tooltip."""
        if on == self.compact:
            return
        self.compact = on
        self.setFixedWidth(self.COMPACT if on else self.WIDE)
        self.lay.setContentsMargins(10 if on else 14, 30, 10 if on else 14, 16)
        for w in self.wide_logo:
            w.setVisible(not on)
        self.small_logo.setVisible(on)
        self.status_box.setVisible(not on)
        self.compact_dot.setVisible(on)
        self.compact_dot.setToolTip(f"{self.status_title.text()}\n{self.status_text.text()}")
        self.version.setText("" if on else f"PAGER {__version__}")
        for key, btn in self.buttons.items():
            btn.setText("" if on else f"  {self.texts[key]}")
            btn.setToolTip(self.texts[key] if on else "")
        self.set_lessons_badge(getattr(self, "_inbox", 0))
        if btn := self.group.checkedButton():
            QTimer.singleShot(0, lambda: self._follow(btn, animated=False))

    def set_lessons_badge(self, inbox: int) -> None:
        """Anzahl offener Entwürfe (und erneut aufgetretener Fehler) am Eintrag „Lessons Learned“."""
        btn = self.buttons["lessons"]
        self._inbox = inbox
        self.lessons_badge.setText(str(inbox) if inbox < 100 else "99+")
        self.lessons_badge.adjustSize()
        self.lessons_badge.move(23, 3)
        self.lessons_badge.setVisible(bool(inbox))
        btn.setToolTip(f"{inbox} Einträge im Posteingang warten auf Prüfung" if inbox else
                       "Lessons Learned" if self.compact else
                       "Was der Agent früher falsch verstanden hat – und wie es richtig ist")

    def _follow(self, btn: QPushButton, animated: bool = True) -> None:
        self.pill.move_to(btn.geometry(), animated)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if btn := self.group.checkedButton():
            QTimer.singleShot(0, lambda: self._follow(btn, animated=False))

    def showEvent(self, event):
        super().showEvent(event)
        if btn := self.group.checkedButton():
            QTimer.singleShot(0, lambda: self._follow(btn, animated=False))

    def set_status(self, settings: Settings):
        color = C["success"]
        if settings.backend == "chat":
            self.status_title.setText("Copilot Chat")
            host = settings.resolved_chat_url.split("//")[-1].split("/")[0]
            self.status_text.setText(f"Übergabe per Zwischenablage · {host}")
        elif settings.backend == "acp":
            self.status_title.setText(f"{settings.backend_label} · ACP")
            host = (settings.ghe_host.split("//")[-1] or "github.com") if settings.agent == "copilot" else ""
            text = "KI-Agent verbunden über ACP" + (f" · {host}" if host else "")
            if settings.developer_mode:
                text += f"\nFreigaben: {PERMISSION_POLICIES.get(settings.permission_policy, '')}"
            self.status_text.setText(text)
        elif settings.backend == "demo":
            self.status_title.setText("Demo-Modus")
            self.status_text.setText("Antworten werden simuliert.")
            color = "#F5A623"
        else:
            self.status_title.setText("Copilot CLI")
            self.status_text.setText(settings.ghe_host or "github.com")
        self.status_dot.setStyleSheet(f"color: {color}; font-size: 10pt;")
        self.compact_dot.setStyleSheet(f"color: {color}; font-size: 12pt;")
        self.compact_dot.setToolTip(f"{self.status_title.text()}\n{self.status_text.text()}")


MIN_WIDTH, MIN_HEIGHT = 760, 540
COMPACT_BELOW = 1040  # Fensterbreite, ab der die Seitenleiste kompakt wird


class MainWindow(QMainWindow):
    def __init__(self, settings: Settings):
        super().__init__()
        self.settings = settings
        devmode.set_enabled(settings.developer_mode)  # vor dem Aufbau der Seiten
        self.workflows: dict[str, Workflow] = {}
        self._editor_origin: tuple[QWidget, str] | None = None
        self._wizard_from_editor = False
        self.setWindowTitle("PAGER")
        self.setWindowIcon(app_icon())
        self.resize(1320, 860)
        self.setMinimumSize(MIN_WIDTH, MIN_HEIGHT)  # frei skalierbar; schmal → kompakte Seitenleiste
        user_workflow_dir().mkdir(parents=True, exist_ok=True)

        central = QWidget()
        self.setCentralWidget(central)
        row = QHBoxLayout(central)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)

        self.sidebar = Sidebar()
        row.addWidget(self.sidebar)
        self.stack = AnimatedStack()
        row.addWidget(self.stack, 1)

        self.home = HomePage()
        self.wizard = WizardPage(settings)
        self.run = RunPage(settings)
        self.history = HistoryPage(lambda: self.settings.runs_path)
        self.settings_page = SettingsPage(settings)
        self.editor = WorkflowEditorPage(settings)
        self.handoff = HandoffPage(settings)
        self.lessons = LessonsPage(default_store)
        self.chat = ChatPage(settings)
        for page in (self.home, self.wizard, self.run, self.history, self.settings_page, self.editor,
                     self.handoff, self.lessons, self.chat):
            self.stack.addWidget(page)

        # Navigation
        nav = self.sidebar.buttons
        nav["home"].clicked.connect(self.show_home)
        nav["history"].clicked.connect(self.show_history)
        nav["lessons"].clicked.connect(self.show_lessons)
        nav["chat"].clicked.connect(self.show_chat)
        self.chat.open_settings.connect(self.show_settings)
        nav["settings"].clicked.connect(self.show_settings)

        # Ablauf
        self.home.start_workflow.connect(self.start_workflow)
        self.home.edit_workflow.connect(self.edit_workflow)
        self.home.create_requested.connect(self.new_workflow)
        self.home.import_requested.connect(self.import_workflow)
        self.home.reload_requested.connect(self.reload_workflows)
        self.wizard.back_home.connect(self._wizard_back)
        self.wizard.launch.connect(self.launch)
        self.wizard.open_settings.connect(self.show_settings)
        self.run.new_run.connect(self.show_home)
        self.run.edit_answers.connect(lambda wf, a: self.start_workflow(wf, a))
        self.run.running_changed.connect(self._on_running)
        self.history.open_run.connect(self.open_run)
        self.handoff.finished.connect(self._handoff_finished)
        self.handoff.edit_answers.connect(lambda wf, a: self.start_workflow(wf, a))
        self.handoff.later.connect(self.show_home)
        self.settings_page.saved.connect(self._on_settings_saved)
        self.settings_page.intro_requested.connect(self.start_intro)

        # Einführung: Begleiter für den ersten Durchlauf
        self._tour = False
        self.wizard.stage_changed.connect(self._on_wizard_stage)
        self.run.finished_state.connect(lambda state: self._tour_stage("done" if state == "done" else "failed"))
        for page in (self.home, self.wizard, self.run, self.handoff):
            page.coach.end_requested.connect(lambda: self._end_tour(completed=False))
            page.coach.finish_requested.connect(lambda: self._end_tour(completed=True))

        # Workflow-Verwaltung
        self.settings_page.new_workflow.connect(self.new_workflow)
        self.settings_page.edit_workflow.connect(self.edit_workflow)
        self.settings_page.duplicate_workflow.connect(self.duplicate_workflow)
        self.settings_page.delete_workflow.connect(self.delete_workflow)
        self.settings_page.import_workflow.connect(self.import_workflow)
        self.editor.saved.connect(lambda _: self.reload_workflows())
        self.editor.leave.connect(self._leave_editor)
        self.editor.test_requested.connect(self._test_workflow)

        # Lessons Learned: Entwürfe, die der Agent meldet, ohne Neustart anzeigen
        self.lessons.changed.connect(self._update_lessons_badge)
        self._lessons_timer = QTimer(self, interval=4000)
        self._lessons_timer.timeout.connect(self._poll_lessons)
        self._lessons_timer.start()
        self._update_lessons_badge()

        self._on_settings_saved()
        self.show_home()

    # ---- Navigation ----------------------------------------------------
    def _show(self, page: QWidget, nav_key: str, zoom_from: QWidget | None = None, zoom_into=None) -> bool:
        """Seite wechseln. ``zoom_from``: Kachel, die zur Seite aufgeht. ``zoom_into``: Funktion, die die
        Kachel liefert, in die die bisherige Seite zurückschrumpft."""
        current = self.stack.currentWidget()
        if current is self.lessons and page is not self.lessons:
            if not self.lessons.confirm_leave():
                self._sync_nav()
                return False
            self.lessons.discard_editor()
        if current is self.editor and page is not self.editor and page is not self.wizard:
            if not self.editor.confirm_leave():
                self._sync_nav()
                return False
        if current is self.wizard and page not in (self.wizard, self.run, self.handoff):
            if self.wizard.agent_ctx and self.wizard.agent_ctx.busy and QMessageBox.question(
                    self, "Agent arbeitet noch",
                    "Im Agent-Fenster antwortet der Agent gerade. Abbrechen und die Seite verlassen?") \
                    != QMessageBox.Yes:
                self._sync_nav()
                return False
            self.wizard.discard_agent_context()
        if zoom_from is not None:
            self.stack.zoom_from(page, zoom_from)  # Kachel wächst auf die volle Größe
        elif zoom_into is not None:
            self.stack.zoom_back(page, zoom_into)  # Seite schrumpft in ihre Kachel zurück
        else:
            self.stack.setCurrentWidget(page)
        self.sidebar.buttons[nav_key].setChecked(True)
        self._nav_key = nav_key
        return True

    def _sync_nav(self):
        self.sidebar.buttons[getattr(self, "_nav_key", "home")].setChecked(True)

    def show_home(self):
        # Aus einem Workflow (Assistent, Lauf, Übergabe) zurück: die Seite schrumpft in ihre Kachel
        wf = {self.wizard: self.wizard.wf, self.run: self.run.wf, self.handoff: self.handoff.wf}.get(
            self.stack.currentWidget())
        tile = (lambda: self.home.card_for(wf)) if wf is not None else None
        if self._show(self.home, "home", zoom_into=tile):
            self.reload_workflows()  # neue Workflows aus geteilten Ordnern sofort sichtbar
            if self._tour and self.run.coach.stage != "done":
                self._tour_stage("home")
            elif self._tour:  # nach dem ersten Lauf: Einführung ist geschafft
                self._end_tour(completed=True)

    def show_history(self):
        if self._show(self.history, "history"):
            self.history.refresh()

    def show_settings(self):
        self._show(self.settings_page, "settings")

    def show_chat(self):
        self._show(self.chat, "chat")

    def show_lessons(self):
        if self.stack.currentWidget() is self.lessons:  # erneuter Klick: zurück zur Bibliothek
            if self.lessons.confirm_leave():
                self.lessons.show_library()
            self._sync_nav()
            return
        if self._show(self.lessons, "lessons"):
            self.lessons.show_library()

    def _update_lessons_badge(self):
        try:
            counts = default_store().counts()
        except (sqlite3.Error, OSError):
            return
        self.sidebar.set_lessons_badge(counts["entwurf"] + counts["erneut"])

    def _poll_lessons(self):
        self._update_lessons_badge()
        try:
            self.lessons.poll()
        except (sqlite3.Error, OSError):
            pass

    # ---- Workflows laden / ausführen ---------------------------------
    def reload_workflows(self):
        workflows, errors = load_workflows(self.settings.workflow_paths)
        self.workflows = {w.id: w for w in workflows}
        self.home.set_workflows(workflows, errors)
        self.settings_page.set_workflows(workflows)
        self.editor.set_categories(sorted({w.category for w in workflows}))

    def start_workflow(self, wf: Workflow, answers: dict | None = None):
        self._wizard_from_editor = False
        self.wizard.backend_label = self.settings.backend_label
        tile = self.home.card_for(wf) if self.stack.currentWidget() is self.home else None
        self.wizard.start(wf, answers)
        self._show(self.wizard, "home", zoom_from=tile)

    def _wizard_back(self):
        if self._wizard_from_editor:
            self._wizard_from_editor = False
            self.stack.setCurrentWidget(self.editor)
        else:
            self.show_home()

    def launch(self, wf: Workflow, answers: dict):
        self._wizard_from_editor = False
        ctx = self.wizard.take_agent_context()
        if not wf.final_request:  # Workflow ohne abschließenden Auftrag: nur Ergebnisse zeigen
            self.run.complete_without_request(wf, answers, ctx)
            self._show(self.run, "home")
            return
        if self.settings.backend == "chat":
            if ctx:
                ctx.close()
            self._launch_chat(wf, answers)
            return
        self._show(self.run, "home")
        self._tour_stage("running")
        self.run.start(wf, answers, ctx)

    def _launch_chat(self, wf: Workflow, answers: dict):
        """Copilot-Chat-Modus: Prompt bauen, Lauf anlegen, Übergabe-Seite zeigen."""
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            # Copilot Chat liefert immer Text zurück – kein Ergebnisordner, Rückgabe „nur Dateien“ gilt nicht
            prompt, attachments = prepare_prompt(wf, answers)
            ws = RunWorkspace.create(self.settings.runs_path, wf)
            warnings = ws.prepare(wf, answers, prompt, attachments)
            ws.write_meta(
                workflow_id=wf.id, workflow_name=wf.name, icon=wf.icon,
                created=dt.datetime.now().isoformat(timespec="seconds"), status="waiting",
                backend="chat", answers=answers, title=RunPage._run_title(wf, answers))
        except Exception as exc:  # noqa: BLE001 – z. B. Fehler in der Prompt-Vorlage
            QApplication.restoreOverrideCursor()
            QMessageBox.warning(self, "Prompt konnte nicht erstellt werden", str(exc))
            return
        QApplication.restoreOverrideCursor()
        self.handoff.start(wf, answers, ws, prompt, attachments, warnings)
        self._show(self.handoff, "home")
        self._tour_stage("handoff")

    def _handoff_finished(self, ws, wf, meta: dict):
        self.run.show_existing(ws, wf, meta)
        self.run.banner.show_message("success", "Antwort gespeichert – sie ist jetzt auch im Verlauf.")
        self._show(self.run, "home")
        self._tour_stage("done")

    def open_run(self, ws, meta: dict):
        wf = self.workflows.get(meta.get("workflow_id"))
        if meta.get("status") == "waiting":
            self.handoff.resume(ws, wf, meta)
            self._show(self.handoff, "history")
            return
        self.run.show_existing(ws, wf, meta)
        self._show(self.run, "history")

    # ---- Workflow-Editor ------------------------------------------------
    def _open_editor(self):
        origin = self.stack.currentWidget()
        if origin is not self.editor:
            self._editor_origin = (origin, getattr(self, "_nav_key", "home"))
        self._show(self.editor, "settings")

    def _leave_editor(self):
        page, key = self._editor_origin or (self.settings_page, "settings")
        if page in (self.wizard, self.run):
            page, key = self.settings_page, "settings"
        self._show(page, key)

    def new_workflow(self):
        if not self.editor.confirm_leave():
            return
        self.editor.open_new()
        self._open_editor()

    @staticmethod
    def _is_builtin(wf: Workflow) -> bool:
        return bool(wf.source) and wf.source.parent.resolve() == builtin_workflow_dir().resolve()

    def edit_workflow(self, wf: Workflow):
        if not wf.source or not self.editor.confirm_leave():
            return
        if self._is_builtin(wf):
            QMessageBox.information(
                self, "Beispiel-Workflow",
                f"„{wf.name}“ wird mit PAGER mitgeliefert und kann nicht direkt geändert werden.\n\n"
                "Es wird eine eigene Kopie zum Bearbeiten angelegt.")
            self.duplicate_workflow(wf, target_dir=user_workflow_dir())
            return
        try:
            self.editor.open_file(wf.source)
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, "Öffnen fehlgeschlagen", str(exc))
            return
        self._open_editor()

    def duplicate_workflow(self, wf: Workflow, target_dir: Path | None = None):
        if not self.editor.confirm_leave():
            return
        draft = authoring.load_draft(wf.source)
        draft["name"] = f"{draft['name']} (Kopie)"
        draft["id"] = authoring.unique_id(f"{draft['id']}-kopie", list(self.workflows))
        if target_dir is None:
            target_dir = user_workflow_dir() if self._is_builtin(wf) else wf.source.parent
        self.editor.open_new(draft, target_dir=target_dir)
        self._open_editor()

    def delete_workflow(self, wf: Workflow):
        if self._is_builtin(wf):
            QMessageBox.information(
                self, "Beispiel-Workflow",
                "Mitgelieferte Beispiele lassen sich nicht löschen. Unter Einstellungen → Ablage kannst du "
                "sie ausblenden.")
            return
        answer = QMessageBox.question(
            self, "Workflow löschen",
            f"„{wf.name}“ endgültig löschen?\n\nDatei: {wf.source}\n\nBisherige Läufe im Verlauf bleiben erhalten.")
        if answer != QMessageBox.Yes:
            return
        try:
            wf.source.unlink()
        except OSError as exc:
            QMessageBox.warning(self, "Löschen fehlgeschlagen", str(exc))
            return
        self.reload_workflows()

    def import_workflow(self):
        path, _ = QFileDialog.getOpenFileName(self, "Workflow importieren", "", "Workflow (*.yaml *.yml)")
        if not path:
            return
        try:
            wf = load_workflow(Path(path))
        except WorkflowLoadError as exc:
            QMessageBox.warning(self, "Import fehlgeschlagen", f"Die Datei ist kein gültiger Workflow:\n\n{exc.message}")
            return
        target = user_workflow_dir() / f"{wf.id}.yaml"
        if target.exists() and QMessageBox.question(
                self, "Überschreiben?", f"Ein Workflow mit der ID „{wf.id}“ existiert bereits. Ersetzen?") \
                != QMessageBox.Yes:
            return
        shutil.copyfile(path, target)
        self.reload_workflows()
        QMessageBox.information(self, "Importiert", f"„{wf.name}“ wurde importiert.")

    def _test_workflow(self, wf: Workflow):
        self._wizard_from_editor = True
        self.wizard.backend_label = self.settings.backend_label
        self.wizard.start(wf, back_text="←  Zurück zum Editor")
        self.stack.setCurrentWidget(self.wizard)

    # ---- Einführung ---------------------------------------------------------
    def start_intro(self):
        """Einführung: erklären, Verbindung einrichten, ersten Workflow wählen und begleitet durchspielen."""
        if not self.settings_page._apply():  # ungespeicherte Formularwerte nicht verlieren
            return
        before = asdict(self.settings)

        def open_setup() -> bool:
            setup = SetupAssistant(self.settings, dialog)
            result = setup.exec()
            setup.deleteLater()
            return result == QDialog.Accepted

        dialog = IntroAssistant(self.settings, list(self.workflows.values()), open_setup, self)
        accepted = dialog.exec() == QDialog.Accepted
        chosen = dialog.chosen
        dialog.deleteLater()
        if asdict(self.settings) != before:
            try:
                self.settings.save()
            except OSError as exc:
                QMessageBox.warning(self, "Einstellungen", f"Speichern fehlgeschlagen: {exc}")
            self.settings_page.load()
            self._on_settings_saved()
        if not accepted or chosen is None:
            return
        self._tour = True
        self.start_workflow(self.workflows.get(chosen.id, chosen))

    def _on_wizard_stage(self, stage: str):
        self._tour_stage(stage)

    def _tour_stage(self, stage: str):
        """Zeigt den passenden Hinweis der Einführung auf der jeweiligen Seite (andere ausblenden)."""
        if not self._tour:
            return
        page = {"home": self.home, "questions": self.wizard, "agent": self.wizard, "review": self.wizard,
                "running": self.run, "done": self.run, "failed": self.run, "handoff": self.handoff}[stage]
        for p in (self.home, self.wizard, self.run, self.handoff):
            if p is not page:
                p.coach.clear()
        page.coach.show_stage(stage, self.wizard._launch_text() if stage == "review" and self.wizard.wf else "")

    def _end_tour(self, completed: bool):
        self._tour = False
        for p in (self.home, self.wizard, self.run, self.handoff):
            p.coach.clear()
        if completed and not self.settings.intro_done:
            self.settings.intro_done = True
            try:
                self.settings.save()
            except OSError:
                pass
        self.settings_page._update_hero()

    # ---- Sonstiges -------------------------------------------------------
    def _on_running(self, running: bool):
        for btn in self.sidebar.buttons.values():
            btn.setEnabled(not running)

    def _on_settings_saved(self):
        devmode.set_enabled(self.settings.developer_mode)
        self.sidebar.set_status(self.settings)
        skills.refresh(self.settings.skills_dir)  # beim Start und nach Änderungen neu einlesen
        self.chat.settings_changed()
        self.settings_page.show_skills()
        self.reload_workflows()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.sidebar.set_compact(self.width() < COMPACT_BELOW)

    def closeEvent(self, event):
        if self.stack.currentWidget() is self.lessons and not self.lessons.confirm_leave():
            event.ignore()
            return
        if self.stack.currentWidget() is self.editor and not self.editor.confirm_leave():
            event.ignore()
            return
        if self.wizard.agent_ctx and self.wizard.agent_ctx.busy and QMessageBox.question(
                self, "Agent arbeitet noch", "Im Agent-Fenster antwortet der Agent gerade. PAGER trotzdem beenden?") \
                != QMessageBox.Yes:
            event.ignore()
            return
        if self.chat.busy and QMessageBox.question(
                self, "Agent antwortet noch", "Im Chat antwortet der Agent gerade. PAGER trotzdem beenden?") \
                != QMessageBox.Yes:
            event.ignore()
            return
        self.chat.shutdown()
        self.wizard.discard_agent_context()
        if self.run.is_running:
            answer = QMessageBox.question(
                self, "Agent arbeitet noch", "Ein Lauf ist aktiv. Abbrechen und PAGER beenden?")
            if answer != QMessageBox.Yes:
                event.ignore()
                return
            self.run.cancel()
            if self.run.thread:
                self.run.thread.quit()
                self.run.thread.wait(5000)
        super().closeEvent(event)
