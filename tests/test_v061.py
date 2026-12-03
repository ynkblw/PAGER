"""PAGER 0.6.1: „CLI“-Knopf (rohe Ausgabe je Agent in eigenem Fenster) und Lila als Farbe des Entwicklermodus."""

import sys
from pathlib import Path

import pytest

from pager.config import Settings
from pager.core.workflow import Workflow
from pager.core.workspace import PROMPT_FILE, RunWorkspace

from test_backends import fake_cli, posix_only, request
from test_v060 import _pdf, _wait, qapp  # noqa: F401 – Fixture

FAKE_AGENT = Path(__file__).parent / "fake_acp_agent.py"


@pytest.fixture
def dev(qapp):  # noqa: F811
    from pager.ui import devmode

    devmode.set_enabled(True)
    yield qapp
    devmode.set_enabled(False)


# ---------------------------------------------------------------------------
# Rohdaten aus den Backends


def test_acp_run_forwards_raw_protocol(tmp_path):
    from pager.copilot import RunRequest, create_backend

    ws = RunWorkspace(tmp_path / "lauf")
    ws.root.mkdir()
    (ws.root / PROMPT_FILE).write_text("Hallo", encoding="utf-8")
    settings = Settings(backend="acp", agent="custom", agent_command=f'"{sys.executable}" "{FAKE_AGENT}"',
                        timeout_minutes=1, lessons_enabled=False)
    handle = create_backend(settings).start(RunRequest(ws.root, PROMPT_FILE, "w", "W"))
    raw: list[tuple[str, str]] = []
    handle.raw_handler = lambda direction, text: raw.append((direction, text))
    assert "".join(handle.stream()) == "Echo: Hallo"
    directions = {d for d, _ in raw}
    assert {"out", "in"} <= directions
    assert any('"initialize"' in t for d, t in raw if d == "out")
    assert any('"session/prompt"' in t for d, t in raw if d == "out")


@posix_only
def test_cli_backend_forwards_stdout_and_stderr(tmp_path):
    from pager.copilot import CopilotCliBackend

    exe = fake_cli(tmp_path, "print('Antwort', flush=True); sys.stderr.write('Warnung'); sys.stderr.flush()")
    handle = CopilotCliBackend(Settings(copilot_path=exe)).start(request(tmp_path))
    raw: list[tuple[str, str]] = []
    handle.raw_handler = lambda d, t: raw.append((d, t))
    assert "Antwort" in "".join(handle.stream())
    assert raw[0][0] == "out" and raw[0][1].startswith("$ ")
    assert "Antwort" in "".join(t for d, t in raw if d == "stdout")
    assert any(d == "stderr" and "Warnung" in t for d, t in raw)
    assert raw[-1] == ("out", "[Prozess beendet mit Code 0]")


def test_raw_handler_errors_never_break_the_run(tmp_path):
    from pager.copilot import DemoBackend

    handle = DemoBackend().start(request(tmp_path))
    handle.raw_handler = lambda d, t: 1 / 0
    assert "# Beispiel" in "".join(handle.stream())


def test_worker_reports_each_agent_separately(tmp_path, qapp):  # noqa: F811
    """Große PDF: Hilfs-Agent und Haupt-Agent kommen unter eigenem Schlüssel an (→ eigene Fenster)."""
    from pager.ui.pages.run import RunWorker
    from pager.ui.widgets.cli_output import MAIN_AGENT

    big = _pdf(tmp_path / "handbuch.pdf", 101)
    wf = Workflow.model_validate({"id": "x", "name": "Handbuch", "steps": [{"id": "s", "title": "S",
                                  "questions": [{"id": "doc", "label": "Handbuch", "type": "file"}]}]})
    ws = RunWorkspace.create(tmp_path / "runs", wf)
    worker = RunWorker(Settings(backend="demo"), wf, {"doc": str(big)}, ws)
    raw: list[tuple[str, str, str, str]] = []
    closed: list[str] = []
    worker.raw.connect(lambda *a: raw.append(a))
    worker.raw_closed.connect(closed.append)
    worker.run()
    keys = list(dict.fromkeys(k for k, *_ in raw))
    assert keys == ["pdf:handbuch.pdf", MAIN_AGENT]
    titles = {k: t for k, t, *_ in raw}
    assert titles["pdf:handbuch.pdf"] == "Hilfs-Agent · handbuch.pdf"
    assert titles[MAIN_AGENT] == "Agent · Demo-Modus"
    assert closed == ["pdf:handbuch.pdf", MAIN_AGENT]


# ---------------------------------------------------------------------------
# CLI-Fenster


def test_cli_windows_one_per_agent(dev):
    from PySide6.QtWidgets import QWidget

    from pager.ui import devmode
    from pager.ui.widgets.cli_output import MAIN_AGENT, CliOutputs

    host = QWidget()
    host.show()
    cli = CliOutputs(host)
    cli.reset("Agent · Claude Code")
    cli.feed("pdf:a.pdf", "Hilfs-Agent · a.pdf", "out", '{"method": "initialize"}')
    cli.feed("pdf:a.pdf", "Hilfs-Agent · a.pdf", "in", '{"result": {}}')
    cli.close_agent("pdf:a.pdf")
    assert cli.windows() == []  # Fenster erst nach Klick auf „CLI“

    cli.open_all()
    windows = cli.windows()
    assert len(windows) == 2  # Haupt-Agent (wartet noch) + Hilfs-Agent
    helper = cli.agents["pdf:a.pdf"].window
    assert helper.text().splitlines() == ['→ {"method": "initialize"}', '← {"result": {}}']  # Verlauf nachgeliefert
    assert helper.state.text() == "beendet" and "Hilfs-Agent · a.pdf" in helper.windowTitle()
    assert all(w.isVisible() and w.isWindow() for w in windows)

    # Textstrom ohne Präfix, Haupt-Agent läuft
    cli.feed(MAIN_AGENT, "Agent · Claude Code", "stdout", "Hallo ")
    cli.feed(MAIN_AGENT, "Agent · Claude Code", "stdout", "Welt")
    main = cli.agents[MAIN_AGENT].window
    assert main.text() == "Hallo Welt" and main.state.text() == "● arbeitet"

    # Agent, der nach dem Klick startet, bekommt automatisch ein eigenes Fenster
    cli.feed("pdf:b.pdf", "Hilfs-Agent · b.pdf", "in", "x")
    assert len(cli.windows()) == 3 and cli.agents["pdf:b.pdf"].window.isVisible()
    assert len({w.pos().toTuple() for w in cli.windows()}) == 3  # versetzt, nicht übereinander

    cli.finish()
    assert all(w.state.text() == "beendet" for w in cli.windows())

    devmode.set_enabled(False)  # Entwicklermodus aus → Fenster zu
    assert not any(w.isVisible() for w in cli.windows())
    cli.open_all()
    assert not any(w.isVisible() for w in cli.windows())
    devmode.set_enabled(True)

    cli.reset("Agent · Demo-Modus")  # neuer Lauf: alte Fenster weg
    assert cli.windows() == [] and list(cli.agents) == [MAIN_AGENT]
    host.close()


def test_cli_button_only_in_developer_mode(dev):
    from pager.ui import devmode
    from pager.ui.widgets.working_view import WorkingView

    view = WorkingView()
    assert devmode.is_marked(view.cli_btn) and "CLI" in view.cli_btn.text()
    assert not view.cli_btn.isHidden()
    devmode.set_enabled(False)
    assert view.cli_btn.isHidden()
    devmode.set_enabled(True)
    assert not view.cli_btn.isHidden()


def test_run_page_cli_opens_windows_for_running_files_workflow(dev):
    from pager.ui.pages.run import RunPage

    wf = Workflow.model_validate({"id": "d", "name": "Dateien", "result_mode": "files",
                                  "steps": [{"id": "s", "title": "S", "questions": [
                                      {"id": "t", "label": "Titel", "type": "text"}]}]})
    page = RunPage(Settings(backend="demo"))
    page.resize(900, 700)
    page.show()
    page.start(wf, {"t": "Test"})
    assert page.working_card.isVisible() and page.working.cli_btn.isVisible()
    page.working.cli_btn.click()
    assert len(page.cli.windows()) == 1
    window = page.cli.windows()[0]
    assert window.windowTitle() == "CLI – Agent · Demo-Modus"
    assert _wait(dev, lambda: not page.is_running, 20)
    assert "$ demo" in window.text() and "demo-ergebnis.md" in window.text()
    assert window.state.text() == "beendet"
    page.close()


# ---------------------------------------------------------------------------
# Lila = Entwicklermodus


def test_developer_options_are_purple(dev):
    from PySide6.QtGui import QColor

    from pager.ui import devmode
    from pager.ui.pages.handoff import HandoffPage
    from pager.ui.pages.settings import SettingsPage
    from pager.ui.theme import C, STYLESHEET
    from pager.ui.widgets.agent_console import AgentConsole
    from pager.ui.widgets.agent_setup import AgentSetupPanel

    settings = Settings(backend="acp")
    page = SettingsPage(settings)
    assert page.dev_switch._accent == QColor(C["dev"])
    assert any(w.objectName() == "DevCard" for w in page.findChildren(object))
    assert devmode.is_marked(page.timeout)
    panel = AgentSetupPanel(settings, lambda s: None)
    assert devmode.is_marked(panel.policy) and devmode.is_marked(panel.timeout)
    assert devmode.is_marked(panel.form.labelForField(panel.timeout_row))
    assert devmode.is_marked(HandoffPage(settings).toggle)
    assert devmode.is_marked(AgentConsole().raw_btn)

    # Stylesheet: Abzeichen, Protokoll, Rohdaten und CLI-Fenster lila; Lila nur für den Entwicklermodus
    for rule in ("#DevBadge", "#DevLog {", "QPlainTextEdit#AgentRaw", "QPlainTextEdit#CliOutput",
                 'QPushButton[dev="true"]', "#DevCard"):
        block = STYLESHEET.split(rule, 1)[1].split("}", 1)[0]
        assert C["dev"] in block or C["dev_border"] in block, rule
    question = STYLESHEET.split("#QuestionPanel {", 1)[1].split("}", 1)[0]
    assert C["dev"] not in question and "#F4F0FF" not in question


def test_setup_assistant_agent_choice_is_purple(dev):
    from pager.ui import devmode
    from pager.ui.widgets import setup_assistant as SA

    dialog = SA.SetupAssistant(Settings(backend="chat"))
    assert dialog.pages[1] == "agent"
    assert all(devmode.is_marked(card) for card in dialog.cards.values())
