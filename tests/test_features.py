"""Skills, Rückgabe „nur Dateien“, Prompt-Vorschau-Schalter und Drag & Drop im Editor."""

import os
from pathlib import Path

import pytest

from pager.core import authoring as A
from pager.core import skills
from pager.core.prompting import prepare_prompt
from pager.core.workflow import Workflow, load_workflow
from pager.core.workspace import ANSWER_FILE, META_FILE, PROMPT_FILE, RunWorkspace


def _skill(folder: Path, name: str, description: str = "") -> Path:
    folder.mkdir(parents=True)
    (folder / "SKILL.md").write_text(f"---\nname: {name}\ndescription: {description}\n---\n\n# {name}\n",
                                     encoding="utf-8")
    return folder


def test_discover_finds_skills_in_subfolders(tmp_path: Path):
    _skill(tmp_path / "pdf", "pdf", "PDFs lesen")
    _skill(tmp_path / "team" / "tia" / "scl-review", "SCL Review", "SCL-Code prüfen")
    (tmp_path / "team" / "tia" / "scl-review" / "scripts").mkdir()
    (tmp_path / "team" / "tia" / "scl-review" / "scripts" / "SKILL.md").write_text("verschachtelt")
    _skill(tmp_path / ".versteckt" / "x", "x")
    _skill(tmp_path / "andere" / "pdf", "pdf-kopie")
    (tmp_path / "leer").mkdir()

    found, notes = skills.discover(tmp_path)
    assert [s.name for s in found] == ["pdf-kopie", "SCL Review"]  # bei gleichem Ordnernamen gewinnt der erste
    assert found[1].description == "SCL-Code prüfen"
    assert any("doppelt" in n for n in notes)


def test_discover_without_folder():
    assert skills.discover("") == ([], [])
    found, notes = skills.discover("/gibt/es/nicht")
    assert found == [] and notes


def test_skill_without_frontmatter_uses_folder_name(tmp_path: Path):
    (tmp_path / "mein-skill").mkdir()
    (tmp_path / "mein-skill" / "SKILL.md").write_text("Nur Text")
    assert skills.discover(tmp_path)[0][0].name == "mein-skill"


def test_install_copies_into_workspace(tmp_path: Path):
    src = _skill(tmp_path / "quelle" / "pdf", "pdf")
    (src / "scripts").mkdir()
    (src / "scripts" / "lesen.py").write_text("print(1)")
    (src / "__pycache__").mkdir()
    (src / "__pycache__" / "x.pyc").write_text("")
    ws = tmp_path / "lauf"
    ws.mkdir()
    found, _ = skills.discover(tmp_path / "quelle")
    assert skills.install(found, ws) == []
    target = ws / ".claude" / "skills" / "pdf"
    assert (target / "SKILL.md").is_file() and (target / "scripts" / "lesen.py").is_file()
    assert not (target / "__pycache__").exists()
    assert skills.install(found, ws) == []  # erneut: überschreibt ohne Fehler


def test_discover_skill_files_without_skill_md(tmp_path: Path):
    """Lose .md-Dateien mit YAML-Kopf im Wurzelordner und Skill-Ordner mit anders benannter Hauptdatei."""
    (tmp_path / "Protokoll Schreiben.md").write_text(
        "---\r\nname: Protokoll schreiben\r\ndescription: Protokolle erstellen\r\n---\r\nText", encoding="utf-8")
    (tmp_path / "README.md").write_text("# Nur eine Notiz ohne YAML-Kopf")
    sk = tmp_path / "scl-review"
    (sk / "references").mkdir(parents=True)
    (sk / "scl-review.md").write_text("---\nname: scl-review\ndescription: SCL prüfen\n---\n")
    (sk / "index.md").write_text("---\ntitle: Index\n---\n")  # kein name/description → kein Skill
    (sk / "references" / "regeln.md").write_text("---\nname: regeln\n---\n")  # gehört zum Skill

    found, notes = skills.discover(tmp_path)
    assert notes == []
    assert [(s.name, s.folder, s.single_file) for s in found] == [
        ("Protokoll schreiben", "protokoll-schreiben", True),
        ("scl-review", "scl-review", False),
    ]

    ws = tmp_path / "lauf"
    ws.mkdir()
    assert skills.install(found, ws) == []
    base = ws / ".claude" / "skills"
    assert "Protokolle erstellen" in (base / "protokoll-schreiben" / "SKILL.md").read_text(encoding="utf-8")
    assert sorted(p.name for p in (base / "scl-review").iterdir()) == ["SKILL.md", "index.md", "references"]
    assert (base / "scl-review" / "references" / "regeln.md").is_file()


def test_selected_folder_is_itself_a_skill(tmp_path: Path):
    _skill(tmp_path / "pdf", "pdf", "PDFs lesen")
    found, _ = skills.discover(tmp_path / "pdf")
    assert [s.name for s in found] == ["pdf"]


def test_agent_files_skip_pager_files(tmp_path: Path):
    ws = RunWorkspace(tmp_path)
    for rel in (PROMPT_FILE, META_FILE, ANSWER_FILE, "agent_rueckfragen.md", "eingaben/plan/a.pdf",
                ".claude/skills/pdf/SKILL.md", "bericht.md", "daten/tabelle.csv"):
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("x")
    assert [p.relative_to(tmp_path).as_posix() for p in ws.agent_files()] == ["bericht.md", "daten/tabelle.csv"]


def _wf(**extra) -> Workflow:
    return Workflow.model_validate({
        "id": "t", "name": "Test", "steps": [{"id": "s", "title": "S", "questions": [{"id": "a", "label": "A"}]}],
        **extra})


def test_output_instructions_in_prompt(tmp_path: Path):
    out = tmp_path / "ergebnisse"
    files_only = prepare_prompt(_wf(result_mode="files"), {"a": "x"}, output_dir=out)[0]
    assert "nur Dateien (verbindlich)" in files_only and f"`{out}`" in files_only
    assert "Markdown-Datei" in files_only  # auch reiner Text kommt als Datei zurück
    text_mode = prepare_prompt(_wf(), {"a": "x"}, output_dir=out)[0]
    assert "## Dateien" in text_mode and f"`{out}`" in text_mode and "verbindlich" not in text_mode
    chat = prepare_prompt(_wf(result_mode="files"), {"a": "x"})[0]  # Copilot Chat: kein Ergebnisordner
    assert "Ergebnisordner" not in chat and "## Dateien" not in chat


def test_result_files_prefer_output_dir_and_import(tmp_path: Path):
    ws = RunWorkspace(tmp_path / "lauf")
    ws.root.mkdir()
    ws.write_meta(result_file="ergebnis.md")
    (ws.root / "ergebnis.md").write_text("PAGER-Text")
    (ws.root / "hilfe.py").write_text("x")
    assert [p.name for p in ws.result_files()] == ["hilfe.py"]  # kein Ergebnisordner → alles vom Agenten
    outside = tmp_path / "tmp" / "seite.pdf"
    outside.parent.mkdir()
    outside.write_bytes(b"%PDF")
    inside = ws.root / "hilfe.py"
    assert [p.name for p in ws.import_files([str(outside), str(inside), "relativ.pdf", "/gibt/es/nicht"])] \
        == ["seite.pdf"]
    assert [p.relative_to(ws.root).as_posix() for p in ws.result_files()] == ["ergebnisse/seite.pdf"]
    ws.import_files([str(outside)])  # erneut: gleicher Name → seite_2.pdf, nichts geht verloren
    assert sorted(p.name for p in ws.output_dir.iterdir()) == ["seite.pdf", "seite_2.pdf"]


def test_acp_run_reports_activity_and_imports_outside_files(tmp_path: Path):
    import sys

    from pager.agent.events import ToolCall
    from pager.config import Settings
    from pager.copilot import RunRequest, create_backend

    fake = Path(__file__).parent / "fake_acp_agent.py"
    ws = RunWorkspace(tmp_path / "lauf")
    ws.root.mkdir()
    target = tmp_path / "tmp-ordner" / "ofenkaese.pdf"
    target.parent.mkdir()
    (ws.root / PROMPT_FILE).write_text(f"MEDIA:{target}", encoding="utf-8")
    settings = Settings(backend="acp", agent="custom", agent_command=f'"{sys.executable}" "{fake}"',
                        timeout_minutes=1)
    handle = create_backend(settings).start(RunRequest(ws.root, PROMPT_FILE, "w", "W"))
    steps: list[ToolCall] = []
    handle.activity_handler = steps.append
    assert "".join(handle.stream()) == "fertig"
    assert [s.title for s in steps if not s.update] == ["Bibliothek installieren", f"Write {target}"]
    assert handle.written_paths == [str(target)]
    ws.import_files(handle.written_paths)
    assert [p.name for p in ws.result_files()] == ["ofenkaese.pdf"]


def test_new_options_roundtrip(tmp_path: Path):
    draft = A.new_draft()
    assert "result_mode" not in A.clean_draft(draft) and "show_prompt_preview" not in A.clean_draft(draft)
    draft["result_mode"], draft["show_prompt_preview"] = "files", False
    path = tmp_path / "w.yaml"
    A.save_draft(draft, path)
    wf = load_workflow(path)
    assert wf.result_mode == "files" and wf.show_prompt_preview is False
    loaded = A.load_draft(path)
    assert loaded["result_mode"] == "files" and loaded["show_prompt_preview"] is False


# ---------------------------------------------------------------------------
# Drag & Drop in der Gliederung (Logik ohne Mausbedienung)


@pytest.fixture
def editor(tmp_path, monkeypatch):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    monkeypatch.setenv("PAGER_CONFIG_DIR", str(tmp_path))
    from PySide6.QtWidgets import QApplication

    from pager.config import Settings
    from pager.ui.pages.editor import WorkflowEditorPage

    _app = QApplication.instance() or QApplication([])
    page = WorkflowEditorPage(Settings())
    draft = A.new_draft()
    s2, agent, s4 = A.new_step(draft), A.new_agent_step(draft), A.new_step(draft)
    s2["id"], agent["id"], s4["id"] = "zwei", "agent", "vier"
    draft["steps"] += [s2, agent, s4]
    s2["questions"].append(A.new_question(draft, "text", s2))
    s2["questions"][0]["id"] = "q2"
    page.open_new(draft)
    return page


def _ids(page):
    return [s["id"] for s in page.draft["steps"]]


def test_drag_step_to_new_position(editor):
    first = _ids(editor)[0]
    editor._drop("step:0", "step:2", "below")
    assert _ids(editor) == ["zwei", "agent", first, "vier"]
    editor._drop("step:3", "general", "below")
    assert _ids(editor)[0] == "vier"
    editor._drop("step:0", "prompt", "above")
    assert _ids(editor)[-1] == "vier"
    assert editor.dirty and editor._current_key == "step:3"


def test_drag_question_between_steps(editor):
    assert editor._plan_drop("q:0:0", "step:2", "on") is None  # nicht ins Agent-Fenster
    assert editor._plan_drop("q:0:0", "prompt", "above") is None
    moved = editor.draft["steps"][0]["questions"][0]["id"]
    editor._drop("q:0:0", "q:1:0", "below")
    assert [q["id"] for q in editor.draft["steps"][1]["questions"]] == ["q2", moved]
    editor._drop("q:1:1", "step:3", "on")
    assert [q["id"] for q in editor.draft["steps"][3]["questions"]] == [moved]
    assert editor._current_key == "q:3:0"


def test_result_files_hide_helper_files(tmp_path: Path):
    ws = RunWorkspace(tmp_path)
    for rel in ("ergebnisse/bericht.pdf", "ergebnisse/bericht.md", "ergebnisse/make_pdf.py",
                "ergebnisse/build.log", "ergebnisse/~$tabelle.xlsx", "ergebnisse/tabelle.xlsx",
                "ergebnisse/notizen.md", "ergebnisse/venv/lib/x.txt", "hilfsdateien/skript.py"):
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("x")
    assert [p.name for p in ws.result_files()] == ["bericht.pdf", "notizen.md", "tabelle.xlsx"]


def test_result_files_show_scripts_if_nothing_else(tmp_path: Path):
    ws = RunWorkspace(tmp_path)
    (tmp_path / "ergebnisse").mkdir()
    (tmp_path / "ergebnisse" / "auswertung.py").write_text("x")
    (tmp_path / "ergebnisse" / "lauf.log").write_text("x")
    assert [p.name for p in ws.result_files()] == ["auswertung.py"]  # Skript ist hier das Ergebnis


def test_final_request_roundtrip_and_summary(tmp_path: Path):
    from pager.core.prompting import completion_summary

    draft = A.new_draft()
    assert "final_request" not in A.clean_draft(draft)
    draft["final_request"] = False
    path = tmp_path / "w.yaml"
    A.save_draft(draft, path)
    wf = load_workflow(path)
    assert wf.final_request is False
    qid = wf.questions[0].id
    text = completion_summary(wf, {qid: "Antwort X"})
    assert text.startswith(f"# {wf.name}") and "Antwort X" in text


# ---------------------------------------------------------------------------
# Version 0.4: ID folgt dem Namen, Entwicklermodus, Einrichtungsassistent


def test_renamed_workflow_id_and_file_follow_name(editor, tmp_path: Path):
    target = tmp_path / "workflows"
    editor.open_new(None, target_dir=target)
    editor.general.name.setText("Lieferanten Check")
    assert editor.draft["id"] == "lieferanten-check"
    assert editor.save() and (target / "lieferanten-check.yaml").exists()

    # bereits gespeichert: Umbenennen ändert ID und Dateinamen beim nächsten Speichern
    editor.open_file(target / "lieferanten-check.yaml")
    editor._select("general")
    editor.general.name.setText("Lieferantenbewertung")
    assert editor.draft["id"] == "lieferantenbewertung"
    assert editor.save()
    assert sorted(p.name for p in target.glob("*.yaml")) == ["lieferantenbewertung.yaml"]
    assert load_workflow(target / "lieferantenbewertung.yaml").id == "lieferantenbewertung"

    # von Hand vergebene ID bleibt beim Umbenennen erhalten
    editor.general.wf_id.setText("eigene-id")
    editor.general.name.setText("Noch ein Name")
    assert editor.draft["id"] == "eigene-id"


def test_renamed_workflow_avoids_existing_file(editor, tmp_path: Path):
    target = tmp_path / "workflows"
    target.mkdir()
    (target / "ziel.yaml").write_text("id: ziel\n")
    editor.open_new(None, target_dir=target)
    editor.general.name.setText("Quelle")
    assert editor.save()
    editor.open_file(target / "quelle.yaml")
    editor._select("general")
    editor.general.name.setText("Ziel")
    assert editor.save()
    assert sorted(p.name for p in target.glob("*.yaml")) == ["ziel.yaml", "ziel_2.yaml"]
    assert (target / "ziel.yaml").read_text() == "id: ziel\n"  # fremde Datei unangetastet


def test_settings_defaults_and_migration(tmp_path: Path, monkeypatch):
    import json

    from pager.config import Settings

    monkeypatch.setenv("PAGER_CONFIG_DIR", str(tmp_path))
    fresh = Settings()
    assert fresh.permission_policy == "allow" and fresh.developer_mode is False
    # 0.3 hat „ask“ als Standard mitgespeichert → wird zu „alles erlauben“
    Settings.file().write_text(json.dumps({"backend": "acp", "permission_policy": "ask"}), encoding="utf-8")
    assert Settings.load().permission_policy == "allow"
    # bewusst gewählte Freigaben (neues Schema) bleiben erhalten
    s = Settings(permission_policy="ask", developer_mode=True)
    s.save()
    loaded = Settings.load()
    assert loaded.permission_policy == "ask" and loaded.developer_mode is True


def test_devmode_binding_follows_switch(editor):
    from PySide6.QtCore import QObject

    from pager.ui import devmode

    seen = []
    owner = QObject()
    devmode.set_enabled(False)
    devmode.bind(owner, seen.append)
    devmode.set_enabled(True)
    devmode.set_enabled(True)  # keine doppelte Meldung
    del owner  # Bindung endet mit dem Empfänger
    import gc
    gc.collect()
    devmode.set_enabled(False)
    assert seen == [False, True]


def test_setup_assistant_steps(editor, monkeypatch):
    from pager.config import Settings
    from pager.ui import devmode
    from pager.ui.widgets import setup_assistant as SA

    assert SA.normalize_host(" firma.ghe.com/ ") == "https://firma.ghe.com"
    assert SA.normalize_host("") == ""
    devmode.set_enabled(False)
    s = Settings(backend="chat", agent="claude-code")
    dialog = SA.SetupAssistant(s)
    assert dialog.pages == ["welcome", "host", "test"] and dialog.agent == "copilot"
    devmode.set_enabled(True)
    dialog = SA.SetupAssistant(s)
    assert dialog.pages == ["welcome", "agent", "host", "test"] and dialog.agent == "claude-code"
    dialog.host.setText("firma.ghe.com")
    dialog._ok = True
    dialog._finish()
    assert (s.backend, s.agent, s.ghe_host, s.setup_done) == ("acp", "claude-code", "https://firma.ghe.com", True)
    devmode.set_enabled(False)


def test_windows_icon_uses_bitmaps_for_small_sizes(editor, tmp_path: Path):
    """Explorer/Taskleiste zeigen PNG-komprimierte Einträge unter 256 px nicht überall an."""
    import struct
    import sys

    from PySide6.QtGui import QImageReader

    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
    import build

    ico = tmp_path / "pager.ico"
    build.write_ico(ico, sizes=(16, 32, 256))
    data = ico.read_bytes()
    _, kind, count = struct.unpack_from("<HHH", data)
    assert (kind, count) == (1, 3)
    for i, size in enumerate((16, 32, 256)):
        _, _, _, _, _, bpp, length, offset = struct.unpack_from("<BBBBHHII", data, 6 + 16 * i)
        entry = data[offset:offset + length]
        assert bpp == 32
        assert entry.startswith(b"\x89PNG") == (size == 256)
        if size < 256:
            assert struct.unpack_from("<Iii", entry) == (40, size, size * 2)
    reader = QImageReader(str(ico))
    assert reader.imageCount() == 3 and not reader.read().isNull()
