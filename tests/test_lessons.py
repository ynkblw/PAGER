"""Lessons-Learned-Bibliothek: Datenbank, MCP-Server, automatische Einbindung und Oberfläche."""

import json
import os
import subprocess
from pathlib import Path

import pytest

from pager.agent import profiles as P
from pager.config import Settings
from pager.core.workspace import RunWorkspace
from pager.lessons import LessonError, LessonStore, format_compact
from pager.lessons import provision
from pager.lessons.mcp_server import LessonsServer

RULE = {"title": "Feldbus-Adressen sind hexadezimal", "wrong": "Adresse 10 als dezimal 10 gelesen",
        "correct": "Adressen hexadezimal lesen: 10 = 16", "situation": "eine Profinet-Adresse eingetragen wird"}
EXCERPT = [{"role": "assistant", "content": "Ich trage Adresse 10 (dezimal) ein."},
           {"role": "user", "content": "Nein, falsch – Feldbus-Adressen sind bei uns hexadezimal!"}]


@pytest.fixture
def store(tmp_path, monkeypatch) -> LessonStore:
    monkeypatch.setenv("PAGER_LESSONS_DB", str(tmp_path / "lessons.db"))
    return LessonStore(tmp_path / "lessons.db")


def test_manual_lesson_is_confirmed_and_validated(store):
    lesson = store.create({**RULE, "tags": ["Profinet", "#adressen", "Profinet"], "scope_filetypes": "scl, .XML"})
    assert lesson.status == "bestaetigt" and lesson.source == "manuell"
    assert lesson.tags == ["adressen", "Profinet"] and lesson.scope_filetypes == ["*.scl", "*.xml"]
    assert lesson.reason is None  # nichts erfinden: bleibt leer
    with pytest.raises(LessonError, match="Fehlannahme"):
        store.create({"title": "x", "correct": "y", "wrong": "  "})
    with pytest.raises(LessonError, match="zu lang"):
        store.create({**RULE, "reason": "x" * 2001})
    assert "Grund" not in format_compact(lesson) and "richtig: Adressen hexadezimal" in format_compact(lesson)


def test_capture_creates_draft_is_idempotent_and_merges(store):
    ctx = {"session_id": "lauf-1", "project": "Inbetriebnahme", "files": ["ob1.SCL"]}
    first = store.capture(RULE, EXCERPT, ctx)
    assert first["action"] == "created" and first["status"] == "entwurf"
    draft = store.get(first["lesson_id"])
    assert draft.scope_project == "Inbetriebnahme" and draft.scope_filetypes == ["*.scl"]
    assert "hexadezimal!" in store.occurrences(draft.id)[0]["excerpt"]

    # Agent und Hook melden dieselbe Nachricht → kein zweiter Eintrag
    assert store.capture({**RULE, "title": "anders"}, EXCERPT, ctx)["action"] == "ignored"

    # Entwürfe bekommt der Agent nicht
    assert store.search("Feldbus Adresse") == []
    assert store.search("Feldbus Adresse", include_drafts=True)[0].id == draft.id

    store.confirm(draft.id)
    assert [l.id for l in store.search("profinet adresse eintragen")] == [draft.id]

    # gleiche Korrektur in einer anderen Sitzung → zusammengeführt und als „erneut aufgetreten“ markiert
    again = store.capture({**RULE, "title": "Feldbus-Adressen immer hexadezimal"},
                          [{"role": "user", "content": "Schon wieder dezimal!"}], {**ctx, "session_id": "lauf-2"})
    assert again["action"] == "merged" and again["lesson_id"] == draft.id
    merged = store.get(draft.id)
    assert merged.occurrence_count == 2 and merged.recurred_at
    assert store.counts()["erneut"] == 1
    store.update(draft.id, {"title": "Feldbus-Adressen (Profinet) sind hexadezimal"})
    assert store.get(draft.id).recurred_at is None  # Überarbeiten quittiert den Hinweis


def test_unrelated_capture_is_not_merged(store):
    store.capture(RULE, EXCERPT, {"session_id": "a"})
    other = store.capture({"title": "Datumsangaben im Bericht als TT.MM.JJJJ", "wrong": "ISO-Datum",
                           "correct": "deutsches Datumsformat"}, [{"role": "user", "content": "Datum falsch"}],
                          {"session_id": "a"})
    assert other["action"] == "created" and store.counts()["entwurf"] == 2


def test_auto_confirm_threshold(store):
    low = store.capture({**RULE, "confidence": 0.5}, EXCERPT, {"session_id": "s"}, auto_confirm=0.8)
    assert low["status"] == "entwurf"
    high = store.capture({"title": "Werte in mm, nicht in cm", "wrong": "cm", "correct": "mm", "confidence": 0.95},
                         [{"role": "user", "content": "mm!"}], {"session_id": "s"}, auto_confirm=0.8)
    assert high["status"] == "bestaetigt"


def test_for_context_respects_scope_and_limit(store):
    general = store.create({"title": "Allgemein", "wrong": "a", "correct": "b"})
    project = store.create({**RULE, "scope_project": "Anlage A"})
    other = store.create({"title": "Nur Anlage B", "wrong": "a", "correct": "b", "scope_project": "Anlage B"})
    scl = store.create({"title": "Nur SCL", "wrong": "a", "correct": "b", "scope_filetypes": ["*.scl"]})
    ids = [l.id for l in store.for_context(project="anlage a", files=["x.scl"])]
    assert ids[0] == project.id and other.id not in ids and {general.id, scl.id} <= set(ids)
    assert scl.id not in [l.id for l in store.for_context(project="Anlage A", files=["x.xlsx"])]
    for i in range(8):
        store.create({"title": f"Regel {i}", "wrong": "a", "correct": "b"})
    assert len(store.for_context(limit=50)) == 5  # Kontext schlank halten


def test_status_supersede_merge_and_applied(store):
    old = store.create(RULE)
    new = store.create({**RULE, "title": "Profinet-Adressen: hexadezimal", "supersedes_id": old.id})
    assert store.get(old.id).status == "veraltet" and new.supersedes_id == old.id
    assert store.mark_applied(old.id) is None  # veraltete Lessons zählen nicht
    assert store.mark_applied(new.id[:8]).applied_count == 1  # Kurz-ID aus dem Kontext genügt

    draft = store.capture({"title": "Doppel", "wrong": "x", "correct": "y"}, "Nutzer: falsch", {"session_id": "z"})
    merged = store.merge_into(draft["lesson_id"], new.id)
    assert merged.occurrence_count == 2 and store.get(draft["lesson_id"]) is None
    assert store.occurrences(new.id)[0]["session_id"] == "z"
    store.reject(new.id)
    assert store.list("verworfen")[0].id == new.id


def test_retrieval_test_does_not_save(store):
    store.create({"title": "Etwas anderes über Adressen", "wrong": "a", "correct": "b"})
    rank, hits = store.retrieval_test("Profinet Adresse eintragen", RULE)
    assert rank == 1 and hits[0].title == RULE["title"]
    assert len(store.list()) == 1  # nur probeweise geschrieben
    assert store.retrieval_test("Wetterbericht", RULE)[0] is None
    with pytest.raises(LessonError):
        store.retrieval_test("x", {"title": "nur Titel"})


def test_mcp_server_tools(store, monkeypatch):
    monkeypatch.setenv("PAGER_LESSONS_PROJECT", "Inbetriebnahme")
    monkeypatch.setenv("PAGER_LESSONS_SESSION", "lauf-7")
    server = LessonsServer(store)
    init = server.handle({"jsonrpc": "2.0", "id": 1, "method": "initialize",
                          "params": {"protocolVersion": "2025-06-18", "capabilities": {}}})
    assert init["result"]["protocolVersion"] == "2025-06-18" and "lessons_capture" in init["result"]["instructions"]
    names = {t["name"] for t in server.handle({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})["result"]["tools"]}
    assert names == {"lessons_for_context", "lessons_search", "lessons_capture", "lessons_mark_applied"}

    def call(name, args):
        res = server.handle({"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                             "params": {"name": name, "arguments": args}})["result"]
        return res["isError"], res["content"][0]["text"]

    err, text = call("lessons_capture", {"excerpt": EXCERPT, "lesson": RULE})
    result = json.loads(text)
    assert not err and result["action"] == "created"
    lesson = store.get(result["lesson_id"])
    assert lesson.scope_project == "Inbetriebnahme" and store.occurrences(lesson.id)[0]["session_id"] == "lauf-7"
    assert call("lessons_for_context", {})[1].startswith("Keine passenden")  # Entwurf noch nicht freigegeben
    store.confirm(lesson.id)
    err, text = call("lessons_for_context", {"files": ["a.scl"]})
    assert "[Lesson " in text and "richtig: Adressen hexadezimal" in text
    assert "Feldbus" in call("lessons_search", {"query": "Feldbus"})[1]
    assert call("lessons_mark_applied", {"lesson_id": lesson.id})[0] is False
    assert call("lessons_capture", {"excerpt": EXCERPT, "lesson": {"title": "x"}})[0] is True  # Pflichtfelder
    # kein Werkzeug zum Bestätigen/Löschen
    bad = server.handle({"jsonrpc": "2.0", "id": 4, "method": "tools/call",
                         "params": {"name": "lessons_confirm", "arguments": {}}})
    assert bad["error"]["code"] == -32602
    assert server.handle({"jsonrpc": "2.0", "method": "notifications/initialized"}) is None


def test_mcp_server_starts_with_configured_command(tmp_path, monkeypatch):
    """Der Eintrag, den PAGER an den Agenten übergibt, startet einen funktionierenden Server."""
    monkeypatch.setenv("PAGER_DATA_DIR", str(tmp_path))
    monkeypatch.delenv("PAGER_LESSONS_DB", raising=False)
    entry = provision.mcp_server_entry({"project": "Demo", "session": "lauf-1"})
    assert entry["name"] == "lessons" and entry["env"]["PAGER_LESSONS_DB"] == str(tmp_path / "lessons.db")
    assert entry["env"]["PAGER_LESSONS_PROJECT"] == "Demo"
    requests = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05"}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
         "params": {"name": "lessons_capture", "arguments": {"excerpt": EXCERPT, "lesson": RULE}}},
    ]
    out = subprocess.run([entry["command"], *entry["args"]], input="\n".join(json.dumps(r) for r in requests) + "\n",
                         capture_output=True, text=True, timeout=30, env={**os.environ, **entry["env"]})
    replies = [json.loads(line) for line in out.stdout.splitlines()]
    assert [r["id"] for r in replies] == [1, 2], out.stderr
    assert json.loads(replies[1]["result"]["content"][0]["text"])["action"] == "created"
    assert LessonStore(tmp_path / "lessons.db").list("entwurf")[0].scope_project == "Demo"


def test_build_launch_adds_lessons_server(tmp_path):
    s = Settings(agent="custom", agent_command="agent --acp",
                 mcp_servers=[{"name": "tia", "command": "tia.exe", "args": []}])
    launch = P.build_launch(s, {"project": "Wf", "session": "2026-12-01_lauf"})
    assert [m["name"] for m in launch.mcp_servers] == ["tia", "lessons"]
    lessons = launch.mcp_servers[1]
    assert lessons["env"]["PAGER_LESSONS_SESSION"] == "2026-12-01_lauf"
    from pager.agent.acp import _mcp_server
    acp = _mcp_server(lessons)
    assert acp["name"] == "lessons" and {"name": "PAGER_LESSONS_PROJECT", "value": "Wf"} in acp["env"]

    s.lessons_enabled = False
    assert [m["name"] for m in P.build_launch(s).mcp_servers] == ["tia"]
    s.lessons_enabled = True
    s.mcp_servers.append({"name": "lessons", "command": "eigener.exe"})  # eigener Server gleichen Namens hat Vorrang
    assert [m["command"] for m in P.build_launch(s).mcp_servers] == ["tia.exe", "eigener.exe"]


def test_provision_writes_skill_and_hint_once(tmp_path):
    claude = tmp_path / ".claude" / "CLAUDE.md"
    claude.parent.mkdir(parents=True)
    claude.write_text("# Eigene Regeln\n", encoding="utf-8")
    assert provision.install(tmp_path) == []
    assert provision.install(tmp_path) == []  # zweimal → Abschnitt nur einmal
    text = claude.read_text(encoding="utf-8")
    assert text.startswith("# Eigene Regeln") and text.count("lessons:start") == 1
    assert "lessons_capture" in (tmp_path / ".github" / "copilot-instructions.md").read_text(encoding="utf-8")
    skill = (tmp_path / ".claude" / "skills" / "lessons-learned" / "SKILL.md").read_text(encoding="utf-8")
    assert skill.startswith("---\nname: lessons-learned")
    assert RunWorkspace(tmp_path).agent_files() == []  # nichts davon erscheint als Ergebnis
    assert provision.active(Settings(backend="acp")) and not provision.active(Settings(backend="chat"))
    assert not provision.active(Settings(backend="acp", lessons_enabled=False))


# ---------------------------------------------------------------------------
# Oberfläche (offscreen)


@pytest.fixture
def qt_app():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    from pager.ui import theme

    app = QApplication.instance() or QApplication([])
    theme.apply(app)
    return app


def test_lessons_page_editor_and_inbox(qt_app, store, monkeypatch):
    from PySide6.QtWidgets import QMessageBox

    from pager.ui.pages.lessons import LessonCard, LessonsPage

    page = LessonsPage(lambda: store)
    page.resize(1100, 800)
    page.show()
    page.show_library()
    assert page.cards.count() == 2  # Hinweis „noch keine Lessons“ + Abstand

    page.new_lesson()
    ed = page.editor
    ed.title.setText(RULE["title"])
    ed.correct.setPlainText(RULE["correct"])
    ed.wrong.setPlainText(RULE["wrong"])
    ed.scope_project.setCurrentText("Anlage A")
    ed._update_preview()
    preview = ed.preview_box.itemAt(0).widget()
    assert isinstance(preview, LessonCard) and preview.lesson.title == RULE["title"]
    ed.test_query.setText("Feldbus Adresse")
    ed._run_test()
    assert "Rang 1" in ed.test_result.text()
    assert ed.dirty
    ed.confirm_btn.click()
    assert page.stack.currentWidget() is page.library
    saved = store.list("bestaetigt")
    assert len(saved) == 1 and saved[0].scope_project == "Anlage A"

    # Entwurf aus dem Chat erscheint im Posteingang und lässt sich bestätigen
    draft = store.capture({"title": "Werte in mm", "wrong": "cm", "correct": "mm"},
                          [{"role": "user", "content": "mm, nicht cm!"}], {"session_id": "x"})
    page.set_view("inbox")
    cards = [page.cards.itemAt(i).widget() for i in range(page.cards.count())]
    cards = [c for c in cards if isinstance(c, LessonCard)]
    assert [c.lesson.id for c in cards] == [draft["lesson_id"]]
    assert page.view_buttons["inbox"].text() == "Posteingang (1)"
    cards[0].action.emit("confirm", draft["lesson_id"])
    assert store.get(draft["lesson_id"]).status == "bestaetigt"

    # Ungespeicherte Änderungen: Nachfrage beim Verlassen
    page.edit_lesson(draft["lesson_id"])
    page.editor.title.setText("Werte immer in mm")
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.No)
    assert page.confirm_leave() is False
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.Yes)
    assert page.confirm_leave() is True


def test_sidebar_has_lessons_entry(qt_app, store, tmp_path, monkeypatch):
    monkeypatch.setenv("PAGER_CONFIG_DIR", str(tmp_path / "cfg"))
    monkeypatch.setenv("PAGER_DATA_DIR", str(tmp_path / "data"))
    from pager.ui.main_window import MainWindow

    store.capture(RULE, EXCERPT, {"session_id": "s"})
    win = MainWindow(Settings(runs_dir=str(tmp_path / "runs")))
    assert "lessons" in win.sidebar.buttons
    assert win.sidebar.lessons_badge.text() == "1" and not win.sidebar.lessons_badge.isHidden()
    win.show_lessons()
    assert win.stack.currentWidget() is win.lessons and win.sidebar.buttons["lessons"].isChecked()
    win._lessons_timer.stop()
    win.close()


def test_library_cards_show_summary_and_expand(qt_app, store):
    from pager.ui.pages.lessons import ElidedLabel, LessonCard, LessonsPage

    lesson = store.create(RULE)
    page = LessonsPage(lambda: store)
    page.resize(1100, 800)
    page.show()
    page.show_library()
    card = page.cards.itemAt(0).widget()
    assert isinstance(card, LessonCard) and not card.expanded  # zugeklappt: nur der Titel
    assert [w.full for w in card.findChildren(ElidedLabel)] == [lesson.title]
    assert card.details.isHidden()
    card.toggle()
    assert card.expanded
    page.refresh()  # bleibt beim Neuladen aufgeklappt
    assert page.cards.itemAt(0).widget().expanded
