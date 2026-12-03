"""Automatische Ausführung (KI-Agent über ACP / Copilot CLI / Demo): Prompt senden, Antwort live anzeigen."""

from __future__ import annotations

import datetime as dt
import time
from pathlib import Path
from typing import Any

from PySide6.QtCore import QMarginsF, QObject, QThread, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices, QPageLayout, QPageSize, QTextDocument
from PySide6.QtPrintSupport import QPrinter
from PySide6.QtWidgets import (
    QFileDialog, QHBoxLayout, QMessageBox, QProgressBar, QTextBrowser, QVBoxLayout, QWidget,
)

from pager.config import Settings
from pager.core import pdfsplit, skills
from pager.lessons import provision as lessons_provision
from pager.copilot import BackendError, RunCancelled, RunRequest, create_backend
from pager.agent.profiles import AgentSetupError, create_session
from pager.copilot.acp_backend import AgentRunHandle
from pager.core.prompting import completion_summary, missing_fixed_files, prepare_prompt
from pager.core.workflow import Workflow
from pager.core.workspace import ANSWER_FILE, PROMPT_FILE, RunWorkspace, result_name
from pager.ui.markdown_view import CSS as MARKDOWN_CSS
from pager.ui.markdown_view import to_html
from pager.ui.theme import shadow
from pager.agent.events import QuestionRequest
from pager.ui.widgets.agent_console import PermissionPanel, QuestionPanel
from pager.ui.widgets.activity import ActivityLog
from pager.ui.widgets.cli_output import MAIN_AGENT, CliOutputs
from pager.ui.widgets.intro import CoachBanner
from pager.ui.widgets.common import Banner, Card, ElideLabel, button, label
from pager.ui.widgets.result_files import ResultFilesPanel
from pager.ui.widgets.working_view import WorkingView


class RunWorker(QObject):
    status = Signal(str)
    permission = Signal(object)  # PermissionRequest
    activity = Signal(object)  # ToolCall – Arbeitsschritt des Agenten
    log = Signal(str)  # Meldung für das Entwicklerprotokoll
    raw = Signal(str, str, str, str)  # Agent-Schlüssel, Titel, Richtung, Text – für die CLI-Fenster
    raw_closed = Signal(str)  # Agent-Schlüssel: dieser Agent ist fertig
    chunk = Signal(str)
    warning = Signal(str)
    done = Signal()
    failed = Signal(str)
    cancelled = Signal()

    def __init__(self, settings: Settings, wf: Workflow, answers: dict[str, Any], ws: RunWorkspace,
                 session=None):
        super().__init__()
        self.settings = settings.with_model(wf.model)  # festes Modell des Workflows (falls gesetzt)
        self.wf, self.answers, self.ws = wf, answers, ws
        self.session = session  # laufende Agent-Sitzung aus dem Agent-Fenster (optional)
        self.handle = None
        self._cancel_requested = False

    @Slot()
    def run(self):
        try:
            self.status.emit("Unterlagen werden aufbereitet …")
            self.ws.output_dir.mkdir(parents=True, exist_ok=True)
            for path in missing_fixed_files(self.wf):
                self.warning.emit(f"Feste Datei des Workflows nicht gefunden: {path}")
            if self.wf.fixed_files:
                self.log.emit(f"Feste Dateien: {len(self.wf.fixed_files) - len(missing_fixed_files(self.wf))} "
                              "werden mitgegeben")
            if self.wf.model:
                self.log.emit(f"Modell des Workflows: {self.wf.model}")
            self.ws.copy_inputs(self.wf, self.answers)
            split = self._split_large_pdfs()
            prompt, attachments = prepare_prompt(self.wf, self.answers, output_dir=self.ws.output_dir,
                                                 split=split)
            for w in self.ws.prepare(self.wf, self.answers, prompt, attachments):
                self.warning.emit(w)
            embedded = sum(1 for a in attachments if a.embedded)
            self.log.emit(f"Prompt erstellt: {_n(len(prompt))} Zeichen, {len(attachments)} Anhänge "
                          f"({embedded} eingebettet)")
            installed = skills.for_agent()
            for w in skills.install(installed, self.ws.root):
                self.warning.emit(w)
            if installed:
                self.log.emit(f"Skills bereitgestellt: {', '.join(s.name for s in installed)}")
            if lessons_provision.active(self.settings):
                for w in lessons_provision.install(self.ws.root):
                    self.warning.emit(w)
                self.log.emit("Lessons-Learned eingebunden (MCP-Server „lessons“, Skill „lessons-learned“)")
            if self._cancel_requested:
                raise RunCancelled()

            backend = create_backend(self.settings, self.session)
            request = RunRequest(
                workspace=self.ws.root,
                prompt_file=PROMPT_FILE,
                workflow_id=self.wf.id,
                workflow_name=self.wf.name,
                answers=self.answers,
                display=[(q.label, q.display(self.answers.get(q.id)))
                         for q in self.wf.questions if q.id in self.answers],
                result_files=self.wf.result_mode == "files",
            )
            self.log.emit(f"Backend: {self.settings.backend_label}"
                          + (" · Sitzung aus dem Agent-Fenster" if self.session else ""))
            self.handle = backend.start(request)
            self.handle.permission_handler = self.permission.emit
            self.handle.activity_handler = self.activity.emit
            self.handle.log_handler = self.log.emit
            title = self.main_title(self.settings)
            self.handle.raw_handler = lambda direction, text: self.raw.emit(MAIN_AGENT, title, direction, text)
            if self._cancel_requested:
                raise RunCancelled()
            who = self.settings.backend_label if self.settings.backend == "acp" else "Copilot"
            self.status.emit(f"{who} arbeitet …")
            for piece in self.handle.stream():
                self.chunk.emit(piece)
            # Dateien, die der Agent außerhalb des Arbeitsordners geschrieben hat, übernehmen
            if self.handle.written_paths:
                self.log.emit(f"Geschriebene Dateien: {len(self.handle.written_paths)}")
            self.ws.import_files(self.handle.written_paths)
            self.raw_closed.emit(MAIN_AGENT)
            self.done.emit()
        except RunCancelled:
            self.raw_closed.emit(MAIN_AGENT)
            self.cancelled.emit()
        except BackendError as exc:
            self.raw_closed.emit(MAIN_AGENT)
            self.failed.emit(str(exc))
        except Exception as exc:  # noqa: BLE001 – unerwartete Fehler sichtbar machen
            self.raw_closed.emit(MAIN_AGENT)
            self.failed.emit(f"Unerwarteter Fehler: {type(exc).__name__}: {exc}")

    @staticmethod
    def main_title(settings: Settings) -> str:
        """Titel des CLI-Fensters für den Agenten, der den abschließenden Auftrag bearbeitet."""
        return f"Agent · {settings.backend_label}"

    def _split_large_pdfs(self) -> dict:
        """Große PDFs (> 100 Seiten) vorab in Markdown-Teile zerlegen – je PDF ein Hilfs-Agent mit eigener
        Sitzung (eigener Kontext). Fehlende Teile ergänzt PAGER aus dem Rohtext."""
        jobs = pdfsplit.plan(self.ws.root, self.wf, self.answers)
        if not jobs:
            return {}
        agent = self.settings.backend in ("acp", "demo")
        for i, job in enumerate(jobs, 1):
            if self._cancel_requested:
                raise RunCancelled()
            self.status.emit(f"Große PDF wird zerlegt: {job.name} ({job.pages} Seiten, {len(job.parts)} Teile)"
                             + (f" · {i}/{len(jobs)}" if len(jobs) > 1 else ""))
            self.log.emit(f"{job.name}: {job.pages} Seiten > {pdfsplit.LARGE_PDF_PAGES} → "
                          f"{len(job.parts)} Markdown-Teile in {job.folder}/")
            pages = pdfsplit.write_raw_text(job, self.ws.root)
            if pages < job.pages:
                self.log.emit(f"{job.name}: auf {job.pages - pages} Seiten kein Text erkennbar (evtl. gescannt)")
            if agent:
                self._run_split_agent(job)
            filled = pdfsplit.fill_missing(job, self.ws.root)
            if filled and agent and self.settings.backend != "demo":
                self.warning.emit(f"{job.name}: {len(filled)} von {len(job.parts)} Teilen hat der Hilfs-Agent nicht "
                                  "geschrieben – PAGER hat sie aus dem extrahierten Text ergänzt.")
            elif filled:
                self.log.emit(f"{job.name}: {len(filled)} Teile aus dem extrahierten Text erstellt")
        return pdfsplit.split_map(jobs)

    def _run_split_agent(self, job) -> None:
        try:
            session = create_session(self.settings, self.ws.root,
                                     {"project": self.wf.name, "session": f"{self.ws.root.name}/pdf"})
        except AgentSetupError as exc:
            self.log.emit(f"Hilfs-Agent nicht verfügbar: {exc}")
            return
        handle = AgentRunHandle(session, pdfsplit.task_prompt(job), max(1, self.settings.timeout_minutes) * 60,
                                owned=True)
        handle.permission_handler = self.permission.emit
        handle.activity_handler = self.activity.emit
        handle.log_handler = lambda text: self.log.emit(f"Hilfs-Agent: {text}")
        key, title = f"pdf:{job.name}", f"Hilfs-Agent · {job.name}"
        handle.raw_handler = lambda direction, text: self.raw.emit(key, title, direction, text)
        self.handle = handle
        try:
            for _ in handle.stream():
                pass  # Antworttext des Hilfs-Agenten wird nicht angezeigt
        except BackendError as exc:
            self.log.emit(f"Hilfs-Agent: {exc}")
        finally:
            self.handle = None
            self.raw_closed.emit(key)
        if self._cancel_requested:
            raise RunCancelled()

    def cancel(self):
        self._cancel_requested = True
        if self.handle:
            self.handle.cancel()


class RunPage(QWidget):
    running_changed = Signal(bool)
    finished_state = Signal(str)  # done | failed | cancelled (für die Einführung)
    new_run = Signal()
    edit_answers = Signal(object, dict)  # Workflow, Antworten

    def __init__(self, settings: Settings, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("Page")
        self.settings = settings
        self.wf: Workflow | None = None
        self.answers: dict[str, Any] = {}
        self.ws: RunWorkspace | None = None
        self.text = ""
        self.thread: QThread | None = None
        self.worker: RunWorker | None = None
        self.started_at = 0.0
        self.warnings: list[str] = []
        self.agent_ctx = None  # vom Assistenten übernommener Arbeitsordner + Sitzung
        self.files_mode = False  # Rückgabe „nur Dateien“: Chat-Ausgabe verborgen, Dateien zum Speichern

        root = QVBoxLayout(self)
        root.setContentsMargins(32, 22, 32, 22)
        root.setSpacing(14)

        head = QHBoxLayout()
        head.setSpacing(12)
        self.icon = label("", "H1")
        head.addWidget(self.icon)
        titles = QVBoxLayout()
        titles.setSpacing(0)
        self.title = ElideLabel("", "H2")
        self.status = ElideLabel("", "Muted")
        titles.addWidget(self.title)
        titles.addWidget(self.status)
        head.addLayout(titles, 1)
        self.elapsed = label("", "Faint")
        head.addWidget(self.elapsed)
        self.cancel_btn = button("Abbrechen", "danger")
        self.cancel_btn.clicked.connect(self.cancel)
        head.addWidget(self.cancel_btn)
        root.addLayout(head)
        self.coach = CoachBanner()  # Hinweis der Einführung
        root.addWidget(self.coach)

        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setRange(0, 0)
        root.addWidget(self.progress)

        self.banner = Banner()
        root.addWidget(self.banner)
        self.permission = PermissionPanel()
        root.addWidget(self.permission)
        self.question = QuestionPanel()
        root.addWidget(self.question)
        self.activity = ActivityLog("Protokoll des Laufs")
        root.addWidget(self.activity)

        self.text_card = Card(margins=6)
        shadow(self.text_card, blur=20, y=2, alpha=12)
        self.view = QTextBrowser()
        self.view.setOpenExternalLinks(True)
        self.view.document().setDefaultStyleSheet(MARKDOWN_CSS)
        self.view.document().setDocumentMargin(18)
        self.text_card.body.addWidget(self.view)
        root.addWidget(self.text_card, 1)

        self.files_card = Card(margins=0)
        shadow(self.files_card, blur=20, y=2, alpha=12)
        self.files = ResultFilesPanel()
        self.files_card.body.addWidget(self.files)
        root.addWidget(self.files_card, 1)
        self.files_card.hide()
        root.setStretch(root.indexOf(self.text_card), 3)
        root.setStretch(root.indexOf(self.files_card), 2)

        # „Nur Dateien“: Ladeansicht statt der (noch unfertigen) Dateien, solange der Agent arbeitet
        self.working_card = Card(margins=0)
        shadow(self.working_card, blur=20, y=2, alpha=12)
        self.working = WorkingView()
        self.working_card.body.addWidget(self.working)
        # Entwicklermodus: rohe Ausgabe jedes arbeitenden Agenten in einem eigenen Fenster („CLI“)
        self.cli = CliOutputs(self)
        self.working.cli_requested.connect(self.cli.open_all)
        root.addWidget(self.working_card, 1)
        self.working_card.hide()

        actions = QHBoxLayout()
        self.folder_btn = button("📂  Arbeitsordner")
        self.folder_btn.clicked.connect(self.open_folder)
        self.edit_btn = button("✎  Angaben anpassen")
        self.edit_btn.setToolTip("Workflow mit denselben Antworten erneut öffnen")
        self.edit_btn.clicked.connect(lambda: self.edit_answers.emit(self.wf, self.answers))
        actions.addWidget(self.folder_btn)
        actions.addWidget(self.edit_btn)
        actions.addStretch()
        self.md_btn = button("Markdown speichern …")
        self.md_btn.clicked.connect(self.save_markdown)
        self.pdf_btn = button("PDF exportieren …")
        self.pdf_btn.clicked.connect(self.save_pdf)
        self.new_btn = button("Neuer Durchlauf", "primary")
        self.new_btn.clicked.connect(self.new_run)
        for b in (self.md_btn, self.pdf_btn, self.new_btn):
            actions.addWidget(b)
        root.addLayout(actions)

        self.render_timer = QTimer(self, interval=120, singleShot=True)
        self.render_timer.timeout.connect(self._render)
        self.clock = QTimer(self, interval=1000)
        self.clock.timeout.connect(self._tick)
        self.files_timer = QTimer(self, interval=1500)  # neue Dateien des Agenten live anzeigen
        self.files_timer.timeout.connect(lambda: self._refresh_files(running=True))

    # ------------------------------------------------------------------
    @property
    def is_running(self) -> bool:
        return self.thread is not None

    def start(self, wf: Workflow, answers: dict[str, Any], agent_ctx=None):
        self.wf, self.answers = wf, answers
        self.agent_ctx = agent_ctx
        self.text = ""
        self.warnings = []
        self.icon.setText(wf.icon)
        self.title.setText(wf.name)
        self.banner.show_message("info", "")
        self.activity.start_run()
        self.ws = agent_ctx.ws if agent_ctx else RunWorkspace.create(self.settings.runs_path, wf)
        self.activity.note(f"Lauf gestartet · Arbeitsordner {self.ws.root}", "▶")
        self.cli.reset(RunWorker.main_title(self.settings.with_model(wf.model)))
        self._set_files_mode(wf.result_mode == "files")
        self._render()
        session = agent_ctx.session if agent_ctx and self.settings.backend == "acp" else None
        self.ws.write_meta(
            workflow_id=wf.id, workflow_name=wf.name, icon=wf.icon,
            created=dt.datetime.now().isoformat(timespec="seconds"),
            status="running", backend=self.settings.backend, result_mode=wf.result_mode,
            answers=answers,
            title=self._run_title(wf, answers),
        )

        self.worker = RunWorker(self.settings, wf, answers, self.ws, session)
        self.thread = QThread(self)
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)
        self.worker.status.connect(self._on_status)
        self.worker.log.connect(self.activity.note)
        self.worker.raw.connect(self.cli.feed)
        self.worker.raw_closed.connect(self.cli.close_agent)
        self.worker.permission.connect(self._on_interaction)
        self.worker.activity.connect(self.activity.add)
        self.worker.chunk.connect(self._on_chunk)
        self.worker.warning.connect(self._on_warning)
        self.worker.done.connect(self._on_done)
        self.worker.failed.connect(self._on_failed)
        self.worker.cancelled.connect(self._on_cancelled)
        self.thread.start()

        self.started_at = time.monotonic()
        self._tick()
        self.clock.start()
        self.files_timer.start()
        self._set_running(True)

    def complete_without_request(self, wf: Workflow, answers: dict[str, Any], agent_ctx=None):
        """Workflow ohne abschließenden Auftrag (``final_request: false``): Lauf ablegen, Ergebnis zeigen.

        Angezeigt werden die Dateien, die der Agent in den Agent-Fenstern angelegt hat, bzw. die
        Angaben und Gesprächsverläufe als Text.
        """
        if agent_ctx:
            ws = agent_ctx.ws
            agent_ctx.close()  # Verläufe sichern, Sitzung beenden
        else:
            ws = RunWorkspace.create(self.settings.runs_path, wf)
            ws.copy_inputs(wf, answers)
        result = ws.write_result(completion_summary(wf, answers), wf.output_name)
        meta = ws.read_meta()
        ws.write_meta(
            workflow_id=wf.id, workflow_name=wf.name, icon=wf.icon,
            created=meta.get("created") or dt.datetime.now().isoformat(timespec="seconds"),
            status="done", backend=self.settings.backend, result_mode=wf.result_mode, final_request=False,
            answers=answers, title=self._run_title(wf, answers), result_file=result.name,
        )
        files = ws.apply_result_names(wf.name)
        ws.write_meta(files=[f.relative_to(ws.root).as_posix() for f in files])
        self.show_existing(ws, wf, ws.read_meta())
        n = len(files)
        self.activity.note(f"Ohne abschließenden Auftrag beendet · {n} Datei(en)", "✓")
        if self.files_mode:
            self.status.setText(f"Abgeschlossen · {n} Datei{'en' if n != 1 else ''}")
            self.banner.show_message(
                "success" if n else "info",
                "Workflow abgeschlossen." if n else "Workflow abgeschlossen – der Agent hat keine Dateien angelegt.")
        else:
            self.status.setText("Abgeschlossen · ohne abschließenden Auftrag an den Agenten")
            self.banner.show_message("success", "Workflow abgeschlossen.")
        self.finished_state.emit("done")

    def show_existing(self, ws: RunWorkspace, wf: Workflow | None, meta: dict[str, Any]):
        """Zeigt einen früheren Lauf aus dem Verlauf an."""
        self.ws, self.wf, self.answers = ws, wf, meta.get("answers", {})
        self.text = ws.read_result()
        self.activity.start_run()
        self.activity.note(f"Arbeitsordner {ws.root} · Status „{meta.get('status', '?')}“ · "
                           f"Backend {meta.get('backend', '?')}", "📂")
        self._set_files_mode(meta.get("result_mode") == "files")
        self.icon.setText(meta.get("icon", "🤖"))
        self.title.setText(meta.get("workflow_name", ws.root.name))
        self.status.setText(f"Lauf vom {_fmt_ts(meta.get('created'))} · {meta.get('title', '')}")
        self.elapsed.setText("")
        if meta.get("status") == "failed":
            self.banner.show_message("error", meta.get("error", "Lauf fehlgeschlagen."))
        elif self.files_mode:
            self.banner.show_message("info", "")
        elif not self.text:
            self.banner.show_message("warning", "Für diesen Lauf liegt kein Ergebnis vor.")
        else:
            self.banner.show_message("info", "")
        self._render()
        self._set_running(False)
        self.edit_btn.setEnabled(wf is not None)

    # ---- Worker-Signale ------------------------------------------------
    def _on_interaction(self, request):
        """Freigabe-Anfrage oder Rückfrage des Agenten während des abschließenden Auftrags."""
        if isinstance(request, QuestionRequest):
            self.question.add(request)
        else:
            self.permission.add(request)

    def _on_status(self, text: str):
        self.status.setText(text)
        self.activity.note(text, "›")

    def _on_chunk(self, piece: str):
        self.text += piece
        if not self.render_timer.isActive():
            self.render_timer.start()

    def _on_warning(self, message: str):
        self.activity.note(message, "⚠️")
        self.warnings.append(message)
        self.banner.show_message("warning", "\n".join(self.warnings))

    def _on_done(self):
        self._render()
        duration = round(time.monotonic() - self.started_at)
        self.activity.note(f"Fertig nach {duration} s · {_n(len(self.text))} Zeichen Antwort", "✓")
        who = self._who()
        if self.files_mode:
            # Chat-Antwort nur ablegen (Nachvollziehbarkeit), angezeigt werden die Dateien
            self.ws.write_result(self.text, ANSWER_FILE)
            self.ws.write_meta(status="done", result_file=ANSWER_FILE, duration_s=duration)
            files = self.ws.apply_result_names(self.wf.name)
            self.ws.write_meta(files=[f.relative_to(self.ws.root).as_posix() for f in files])
            n = len(files)
            self.status.setText(f"Fertig · {n} Datei{'en' if n != 1 else ''} erstellt")
            if not n:
                self.banner.show_message(
                    "warning", "Der Agent hat keine Dateien angelegt. Seine Antwort liegt im Arbeitsordner "
                               f"(📂) unter {ANSWER_FILE}. Prüfe ggf. die Freigaben in den Einstellungen.")
            elif not self.warnings:
                self.banner.show_message("success", f"{who} hat {n} Datei{'en' if n != 1 else ''} erstellt.")
            self._finish()
            self.finished_state.emit("done")
            return
        result = self.ws.write_result(self.text, self.wf.output_name)
        self.ws.write_meta(status="done", result_file=result.name, duration_s=duration)
        files = self.ws.apply_result_names(self.wf.name)  # erst nach result_file (ergebnis.md zählt nicht mit)
        self.ws.write_meta(files=[f.relative_to(self.ws.root).as_posix() for f in files])
        extra = f" · {len(files)} Datei{'en' if len(files) != 1 else ''} erstellt" if files else ""
        self.status.setText(f"Fertig · Ergebnis gespeichert unter {result.name}{extra}")
        if not self.warnings:
            self.banner.show_message("success", f"{who} hat geantwortet.")
        self._finish()
        self.finished_state.emit("done")

    def _on_failed(self, message: str):
        self.activity.note(f"Fehlgeschlagen: {message}", "✕")
        self._render()
        self.ws.write_meta(status="failed", error=message)
        self.status.setText("Fehlgeschlagen")
        self.banner.show_message("error", message)
        self._finish()
        self.finished_state.emit("failed")

    def _on_cancelled(self):
        self.activity.note("Abgebrochen", "■")
        self._render()
        self.ws.write_meta(status="cancelled")
        self.status.setText("Abgebrochen")
        self.banner.show_message("warning", "Der Lauf wurde abgebrochen.")
        self._finish()
        self.finished_state.emit("cancelled")

    def _finish(self):
        self.clock.stop()
        self.files_timer.stop()
        self.activity.finish()
        self.cli.finish()
        self._tick()
        self.permission.cancel_all()
        self.question.cancel_all()
        if self.agent_ctx:
            self.agent_ctx.close()
            self.agent_ctx = None
        if self.thread:
            self.thread.quit()
            self.thread.wait(3000)
        self.thread = None
        self.worker = None
        self._set_running(False)

    # ------------------------------------------------------------------
    def cancel(self):
        self.permission.cancel_all()
        self.question.cancel_all()
        if self.worker:
            self.status.setText("Wird abgebrochen …")
            self.cancel_btn.setEnabled(False)
            self.worker.cancel()

    def _set_files_mode(self, on: bool):
        """„Nur Dateien“: Text verborgen. Sonst Text, darunter Dateien, sobald der Agent welche anlegt."""
        self.files_mode = on
        self.text_card.setVisible(not on)
        for b in (self.md_btn, self.pdf_btn):
            b.setVisible(not on)
        self.files.set_workspace(self.ws)
        self._refresh_files(running=False)

    def _refresh_files(self, running: bool):
        waiting = self.files_mode and running  # Zwischenstände des Agenten nicht zeigen
        self.working_card.setVisible(waiting)
        if waiting:
            self.files_card.hide()
            return
        n = self.files.refresh(running)
        self.files_card.setVisible(self.files_mode or n > 0)

    def _set_running(self, running: bool):
        self.progress.setVisible(running)
        self.cancel_btn.setVisible(running)
        self.cancel_btn.setEnabled(running)
        has_text = bool(self.text) and not running
        for b in (self.md_btn, self.pdf_btn):
            b.setEnabled(has_text)
        if running and self.files_mode:
            self.working.start()
        else:
            self.working.stop()
        self._refresh_files(running)
        for b in (self.new_btn, self.edit_btn, self.folder_btn):
            b.setEnabled(not running)
        self.running_changed.emit(running)

    def _who(self) -> str:
        return self.settings.backend_label if self.settings.backend == "acp" else "Copilot"

    def _render(self):
        bar = self.view.verticalScrollBar()
        at_bottom = bar.value() >= bar.maximum() - 30
        self.view.setHtml(to_html(self.text or f"_Warte auf Antwort von {self._who()} …_"))
        if at_bottom and self.is_running:
            bar.setValue(bar.maximum())

    def _tick(self):
        if self.started_at:
            secs = int(time.monotonic() - self.started_at)
            self.elapsed.setText(f"⏱ {secs // 60:02d}:{secs % 60:02d}")

    @staticmethod
    def _run_title(wf: Workflow, answers: dict[str, Any]) -> str:
        for q in wf.questions:
            if q.type in ("text", "textarea") and answers.get(q.id):
                return str(answers[q.id])[:80]
        return wf.name

    # ---- Aktionen ------------------------------------------------------
    def open_folder(self):
        if self.ws:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.ws.root)))

    def _suggest(self, suffix: str) -> str:
        """Dateiname nach der Regel <Workflow>_<Datum>_ATLai.<endung> (Datum des Laufs)."""
        workflow = self.wf.name if self.wf else (self.ws.read_meta().get("workflow_name", "") if self.ws else "")
        day = self.ws.run_date() if self.ws else dt.date.today()
        name = result_name(workflow, day, suffix)
        return str(Path.home() / name)

    def save_markdown(self):
        path, _ = QFileDialog.getSaveFileName(self, "Ergebnis speichern", self._suggest(".md"),
                                              "Markdown (*.md)")
        if path:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(self.text)

    def save_pdf(self):
        path, _ = QFileDialog.getSaveFileName(self, "Als PDF exportieren", self._suggest(".pdf"),
                                              "PDF (*.pdf)")
        if not path:
            return
        printer = QPrinter(QPrinter.HighResolution)
        printer.setOutputFormat(QPrinter.PdfFormat)
        printer.setOutputFileName(path)
        printer.setPageLayout(QPageLayout(QPageSize(QPageSize.A4), QPageLayout.Portrait,
                                          QMarginsF(18, 18, 18, 18), QPageLayout.Millimeter))
        doc = QTextDocument()
        doc.setDefaultStyleSheet(MARKDOWN_CSS)
        doc.setHtml(to_html(self.text))
        doc.print_(printer)
        QMessageBox.information(self, "PDF exportiert", f"Gespeichert unter:\n{path}")


def _fmt_ts(value: str | None) -> str:
    try:
        return dt.datetime.fromisoformat(value).strftime("%d.%m.%Y %H:%M")
    except (TypeError, ValueError):
        return "?"


def _n(value: int) -> str:
    """Zahl mit Tausenderpunkt (1.204)."""
    return f"{value:,}".replace(",", ".")
