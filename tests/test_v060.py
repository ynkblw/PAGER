"""PAGER 0.6.0: feste Dateien, große PDFs, Mausrad, Einführung, Entwickler-Zeitlimit, responsives Fenster,
Modell je Workflow, Namensregel für Ergebnis-Dateien. (Chat-Verlauf: ``test_chat.py``.)"""

import datetime as dt
import os
import time
from pathlib import Path

import pytest

from pager.config import Settings
from pager.core import authoring as A
from pager.core import pdfsplit
from pager.core.prompting import FIXED_KEY, INPUT_DIR, missing_fixed_files, prepare_prompt
from pager.core.workflow import Workflow
from pager.core.workspace import OUTPUT_DIR, PROMPT_FILE, RunWorkspace, result_name


@pytest.fixture
def qapp(tmp_path, monkeypatch):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    monkeypatch.setenv("PAGER_CONFIG_DIR", str(tmp_path / "cfg"))
    monkeypatch.setenv("PAGER_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("PAGER_LESSONS_DB", str(tmp_path / "data" / "lessons.db"))
    from PySide6.QtWidgets import QApplication

    from pager.ui import theme
    from pager.ui.widgets.common import ShrinkableCombos, WheelScrollsPage

    app = QApplication.instance() or QApplication([])
    theme.apply(app)
    guards = [WheelScrollsPage(app), ShrinkableCombos(app)]
    for g in guards:
        app.installEventFilter(g)
    yield app
    for g in guards:
        app.removeEventFilter(g)


def _wait(app, cond, timeout=15.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        app.processEvents()
        if cond():
            return True
        time.sleep(0.02)
    return False


def _wf(**extra) -> Workflow:
    data = {"id": "pruefung", "name": "Prüfung Angebot", "steps": [
        {"id": "s1", "title": "Unterlagen", "questions": [
            {"id": "angebot", "label": "Angebot", "type": "file"},
            {"id": "notiz", "label": "Notiz", "type": "text"}]}]}
    data.update(extra)
    return Workflow.model_validate(data)


def _pdf(path: Path, pages: int) -> Path:
    """PDF mit Text auf jeder Seite – von Hand geschrieben (Standardschrift Helvetica), damit sie auf
    allen Systemen gleich ist (Qt im Offscreen-Modus hat unter Windows keine Schriften)."""
    objects = ["<< /Type /Catalog /Pages 2 0 R >>",
               "<< /Type /Pages /Kids [{}] /Count {} >>".format(
                   " ".join(f"{4 + 2 * i} 0 R" for i in range(pages)), pages),
               "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    for i in range(1, pages + 1):
        stream = f"BT /F1 14 Tf 72 720 Td (Inhalt der Seite {i} Kennwort-{i:03d}) Tj ET"
        objects.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
                       f"/Resources << /Font << /F1 3 0 R >> >> /Contents {5 + 2 * (i - 1)} 0 R >>")
        objects.append(f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream")
    out, offsets = b"%PDF-1.4\n", []
    for n, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += f"{n} 0 obj\n{body}\nendobj\n".encode("latin-1")
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    out += b"".join(f"{o:010d} 00000 n \n".encode() for o in offsets)
    out += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    path.write_bytes(out)
    return path


# ---------------------------------------------------------------------------
# 1. Feste Dateien


def test_fixed_files_go_into_every_run(tmp_path):
    folder = tmp_path / "workflows"
    folder.mkdir()
    (folder / "vorlage.md").write_text("Feste Vorlage: Gliederung A-B-C", encoding="utf-8")
    norm = tmp_path / "norm.txt"
    norm.write_text("Norm 4711", encoding="utf-8")
    wf = _wf(fixed_files=["vorlage.md", str(norm), "fehlt.pdf"])
    wf.source = folder / "pruefung.yaml"
    assert [p.name for p in missing_fixed_files(wf)] == ["fehlt.pdf"]

    prompt, attachments = prepare_prompt(wf, {"notiz": "x"})
    assert [a.name for a in attachments] == ["vorlage.md", "norm.txt"]
    assert all(a.question == "Feste Unterlagen" for a in attachments)
    assert "Feste Vorlage: Gliederung A-B-C" in prompt and "Norm 4711" in prompt

    ws = RunWorkspace.create(tmp_path / "runs", wf)
    ws.copy_inputs(wf, {})
    assert (ws.root / INPUT_DIR / FIXED_KEY / "vorlage.md").is_file()
    assert (ws.root / INPUT_DIR / FIXED_KEY / "norm.txt").is_file()


def test_draft_keeps_fixed_files_and_model(tmp_path):
    draft = A.new_draft()
    assert A.clean_draft(draft).get("fixed_files") is None and "model" not in A.clean_draft(draft)
    draft["fixed_files"] = ["vorlage.md"]
    draft["model"] = "sonnet"
    path = tmp_path / "wf.yaml"
    A.save_draft(draft, path)
    again = A.load_draft(path)
    assert again["fixed_files"] == ["vorlage.md"] and again["model"] == "sonnet"
    wf, errors = A.validate_draft(again)
    assert not errors and wf.model == "sonnet" and wf.fixed_files == ["vorlage.md"]


# ---------------------------------------------------------------------------
# 2. Große PDFs


def test_large_pdf_plan_and_fallback(tmp_path, qapp):
    small = _pdf(tmp_path / "kurz.pdf", 3)
    big = _pdf(tmp_path / "handbuch.pdf", 105)
    wf = Workflow.model_validate({"id": "x", "name": "X", "steps": [{"id": "s", "title": "S", "questions": [
        {"id": "docs", "label": "Unterlagen", "type": "files"}]}]})
    answers = {"docs": [str(small), str(big)]}
    ws = RunWorkspace.create(tmp_path / "runs", wf)
    ws.copy_inputs(wf, answers)
    jobs = pdfsplit.plan(ws.root, wf, answers)
    assert [j.name for j in jobs] == ["handbuch.pdf"] and jobs[0].pages == 105
    job = jobs[0]
    assert [(p.first, p.last) for p in job.parts] == [(1, 20), (21, 40), (41, 60), (61, 80), (81, 100), (101, 105)]
    assert job.parts[0].rel == "eingaben/docs/handbuch_teile/teil_01_seiten_001-020.md"
    assert pdfsplit.write_raw_text(job, ws.root) == 105
    assert "Kennwort-105" in (ws.root / job.parts[-1].raw).read_text(encoding="utf-8")
    prompt = pdfsplit.task_prompt(job)
    assert pdfsplit.TASK_MARKER in prompt and "Nichts auslassen" in prompt and job.parts[2].rel in prompt
    # Ohne Agent: PAGER ergänzt alle Teile aus dem Rohtext, keine Seite fehlt
    assert len(pdfsplit.fill_missing(job, ws.root)) == 6
    text = "".join((ws.root / p.rel).read_text(encoding="utf-8") for p in job.parts)
    assert all(f"Kennwort-{i:03d}" in text for i in range(1, 106))
    assert pdfsplit.missing_parts(job, ws.root) == []


def test_large_pdf_run_uses_helper_agent_and_parts(tmp_path, qapp):
    from pager.ui.pages.run import RunWorker

    big = _pdf(tmp_path / "handbuch.pdf", 101)
    wf = Workflow.model_validate({"id": "x", "name": "Handbuch prüfen", "steps": [{"id": "s", "title": "S",
                                  "questions": [{"id": "doc", "label": "Handbuch", "type": "file"}]}]})
    ws = RunWorkspace.create(tmp_path / "runs", wf)
    worker = RunWorker(Settings(backend="demo"), wf, {"doc": str(big)}, ws)
    events = {"warning": [], "log": [], "failed": [], "done": []}
    worker.warning.connect(events["warning"].append)
    worker.log.connect(events["log"].append)
    worker.failed.connect(events["failed"].append)
    worker.done.connect(lambda: events["done"].append(True))
    worker.run()
    assert events["failed"] == [] and events["done"] == [True], events
    folder = ws.root / "eingaben" / "doc" / "handbuch_teile"
    parts = sorted(folder.glob("*.md"))
    assert len(parts) == 6 and "Kennwort-101" in parts[-1].read_text(encoding="utf-8")
    assert parts[0].read_text(encoding="utf-8").startswith("# handbuch.pdf – Seiten 1–20")  # vom Hilfs-Agenten
    prompt = (ws.root / PROMPT_FILE).read_text(encoding="utf-8")
    assert "zerlegt in 6 Markdown-Teile" in prompt and "teil_06_seiten_101-101.md" in prompt
    assert "Kennwort-050" not in prompt  # PDF-Inhalt wird nicht mehr eingebettet
    assert not events["warning"]
    assert any("Hilfs-Agent" in line for line in events["log"])


# ---------------------------------------------------------------------------
# 7. Modell je Workflow


def test_model_per_workflow():
    from pager.agent.acp import model_option_value
    from pager.agent.profiles import build_launch

    s = Settings(agent="custom", agent_command="mein-agent --acp", agent_model="opus", lessons_enabled=False)
    assert s.with_model("") is s
    w = s.with_model("haiku")
    assert w.agent_model == "haiku" and w.model == "haiku" and s.agent_model == "opus"
    assert build_launch(w).model == "haiku"
    options = [{"id": "model", "category": "model", "type": "select", "currentValue": "default",
                "options": [{"value": "default", "name": "Default (Opus)"},
                            {"value": "claude-sonnet-4-5", "name": "Sonnet"}]}]
    assert model_option_value(options, "Sonnet") == "claude-sonnet-4-5"
    assert model_option_value(options, "sonnet") == "claude-sonnet-4-5"
    assert model_option_value(options, "gpt") is None and model_option_value([], "x") is None


# ---------------------------------------------------------------------------
# 8. Namensregel


def test_result_files_follow_naming_rule(tmp_path):
    wf = _wf()
    ws = RunWorkspace.create(tmp_path / "runs", wf)
    ws.write_meta(created="2026-12-01T09:30:00", result_file="ergebnis.md")
    (ws.root / "ergebnis.md").write_text("Text")
    out = ws.root / OUTPUT_DIR
    out.mkdir()
    for name in ("bericht.pdf", "anhang.pdf", "tabelle.xlsx"):
        (out / name).write_text(name)
    files = ws.apply_result_names(wf.name)
    names = sorted(f.name for f in files)
    assert names == ["Prüfung-Angebot_2026-12-01_ATLai.pdf", "Prüfung-Angebot_2026-12-01_ATLai.xlsx",
                     "Prüfung-Angebot_2026-12-01_ATLai_2.pdf"]
    assert ws.apply_result_names(wf.name) == files  # idempotent
    assert (ws.root / "ergebnis.md").is_file()  # PAGERs eigene Dateien bleiben
    assert result_name("Agent-Direktkontakt (Test)", dt.date(2026, 1, 2), ".MD") == \
        "Agent-Direktkontakt-Test_2026-01-02_ATLai.md"


# ---------------------------------------------------------------------------
# 3. Mausrad, 5. Zeitlimit nur im Entwicklermodus


def test_wheel_scrolls_page_not_numbers(qapp):
    from PySide6.QtCore import QPoint, QPointF, Qt
    from PySide6.QtGui import QWheelEvent
    from PySide6.QtWidgets import QApplication, QDateEdit, QScrollArea, QSpinBox, QVBoxLayout, QWidget

    area = QScrollArea()
    area.setWidgetResizable(True)
    body = QWidget()
    lay = QVBoxLayout(body)
    spin, date = QSpinBox(), QDateEdit()
    spin.setRange(0, 999)
    spin.setValue(100)
    lay.addWidget(spin)
    lay.addWidget(date)
    lay.addSpacing(3000)
    area.setWidget(body)
    area.resize(300, 200)
    area.show()
    qapp.processEvents()
    before_date = date.date()
    for target in (spin, date, spin.findChild(QWidget, "qt_spinbox_lineedit") or spin):
        ev = QWheelEvent(QPointF(5, 5), QPointF(target.mapToGlobal(QPoint(5, 5))), QPoint(0, 0), QPoint(0, -120),
                         Qt.NoButton, Qt.NoModifier, Qt.NoScrollPhase, False)
        QApplication.sendEvent(target, ev)
    assert spin.value() == 100 and date.date() == before_date
    assert area.verticalScrollBar().value() > 0  # stattdessen wurde die Seite gescrollt
    area.close()


def test_timeout_only_in_developer_mode(qapp):
    from pager.ui import devmode
    from pager.ui.widgets.agent_setup import AgentSetupPanel

    panel = AgentSetupPanel(Settings(backend="acp"), lambda s: None)
    devmode.set_enabled(False)
    assert not panel.form.isRowVisible(panel.timeout_row)
    devmode.set_enabled(True)
    assert panel.form.isRowVisible(panel.timeout_row)
    devmode.set_enabled(False)


# ---------------------------------------------------------------------------
# 6. Responsiv, 4. Einführung


def _widest(page) -> str:
    """Diagnose für Fehlermeldungen: die breitesten sichtbaren Elemente einer Seite."""
    from PySide6.QtWidgets import QWidget

    rows = sorted(((max(w.minimumSizeHint().width(), w.minimumWidth()), type(w).__name__, w.objectName(),
                    w.text()[:25] if callable(getattr(w, "text", None)) else "")
                   for w in page.findChildren(QWidget) if w.isVisibleTo(page)), reverse=True)
    m = page.fontMetrics()
    return f"Schriftbreite 'Beschreibung'={m.horizontalAdvance('Beschreibung')}px; " + "; ".join(map(str, rows[:10]))


def test_window_is_responsive(qapp):
    from pager.ui.main_window import MIN_WIDTH, MainWindow

    win = MainWindow(Settings(backend="demo"))
    win.show()
    assert MIN_WIDTH <= 800
    win.resize(MIN_WIDTH + 20, 560)
    _wait(qapp, lambda: win.sidebar.compact, 3)
    assert win.sidebar.compact and win.sidebar.width() == win.sidebar.COMPACT
    win.editor.open_new()
    win._open_editor()
    for key in ("general", "q:0:0", "step:0", "prompt"):
        win.editor._select(key)
        for _ in range(20):
            qapp.processEvents()
        assert win.editor.scroll.horizontalScrollBar().maximum() == 0, \
            f"Editor › {key} zu breit (Ansicht {win.editor.scroll.viewport().width()} px): " \
            + _widest(win.editor.stack.currentWidget())
    win.editor.dirty = False
    win.show_settings()
    for _ in range(20):
        qapp.processEvents()
    scroll = win.settings_page.findChild(type(win.editor.scroll))
    assert scroll.horizontalScrollBar().maximum() == 0, "Einstellungen zu breit: " + _widest(win.settings_page)
    # Workflow (Fragen, Agent-Fenster, Überprüfung)
    wf = next(iter(win.workflows.values()))
    win.start_workflow(wf)
    for i in range(len(win.wizard._steps())):
        win.wizard._show(i, animate=False)
        for _ in range(30):
            qapp.processEvents()
        assert win.wizard.scroll.horizontalScrollBar().maximum() == 0, \
            f"Workflow-Schritt {i + 1} zu breit: " + _widest(win.wizard.card)
    win.wizard.discard_agent_context()
    win.resize(1300, 820)
    _wait(qapp, lambda: not win.sidebar.compact, 3)
    assert win.sidebar.width() == win.sidebar.WIDE
    win.close()


def test_intro_runs_first_workflow_with_coach(qapp, monkeypatch):
    from PySide6.QtWidgets import QDialog

    from pager.ui.main_window import MainWindow
    from pager.ui.widgets import intro as intro_mod

    settings = Settings()  # Auslieferungszustand: Copilot Chat
    win = MainWindow(settings)
    win.show()

    def fake_exec(dialog):  # Einführung durchklicken: Demo-Modus, erster Workflow
        assert "keep" not in dialog.tiles
        dialog._next()  # Willkommen
        dialog._next()  # So läuft ein Workflow
        dialog._choose_connection("demo")
        assert dialog.next_btn.text() == "Weiter"
        dialog._next()  # Verbindung
        dialog._next()  # Workflow
        assert "Demo-Modus" in dialog.ready_text.text()
        dialog._next()  # Los geht's
        return dialog.result()

    monkeypatch.setattr(intro_mod.IntroAssistant, "exec", fake_exec)
    win.start_intro()
    assert settings.backend == "demo" and Settings.load().backend == "demo"
    assert win._tour and win.stack.currentWidget() is win.wizard
    assert win.wizard.coach.stage == "questions" and win.wizard.coach.isVisibleTo(win.wizard)

    # Pflichtfragen beantworten, Agent-Fenster und Rückmeldung durchlaufen
    wiz = win.wizard
    wiz.answers.update({"thema": "Test", "funktioniert": "ja"})
    wiz._show(len(wiz._steps()) - 1, animate=False)
    assert wiz.coach.stage == "review" and "Start" in wiz.coach.text.text()
    wiz._launch()
    assert win.run.coach.stage == "running"
    assert _wait(qapp, lambda: not win.run.is_running, 20)
    assert win.run.coach.stage == "done" and not win.run.coach.finish_btn.isHidden()
    win.run.coach.finish_requested.emit()
    assert not win._tour and Settings.load().intro_done
    assert win.settings_page.intro_btn.text() == "Einführung wiederholen"
    win.close()


def test_intro_offers_keep_for_existing_connection(qapp):
    from pager.ui.widgets.intro import IntroAssistant

    dialog = IntroAssistant(Settings(backend="acp", setup_done=True), [], lambda: True)
    assert dialog.connection == "keep" and "keep" in dialog.tiles
    dialog._go(3)
    assert not dialog.next_btn.isEnabled()  # ohne Workflow kein Start
    called = []
    dialog = IntroAssistant(Settings(), [_wf()], lambda: called.append(1) or False)
    dialog._go(2)
    dialog._next()  # „KI-Agent verbinden“ → Einrichtungsassistent abgebrochen → bleibt stehen
    assert called and dialog._key() == "connect" and "nicht abgeschlossen" in dialog.connect_hint.text()
