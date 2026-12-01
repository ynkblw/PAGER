"""Der mitgelieferte Hilfe-Skill „pager-hilfe“ muss PAGER vollständig beschreiben.

Diese Tests schlagen fehl, sobald eine neue Einstellung, Seite, ein Übergabe-Modus, Fragetyp, eine
Freigabe-Regel, Agent-Fenster-Option oder ein MCP-Werkzeug hinzukommt, ohne im Skill dokumentiert zu
sein – oder wenn die Version im Skill nicht zur App passt. Dann bitte den Skill ergänzen
(``src/pager/resources/skills/pager-hilfe/``).
"""

import re
from dataclasses import fields
from pathlib import Path

from pager import __version__
from pager.agent.events import PERMISSION_POLICIES
from pager.config import BACKENDS, Settings
from pager.core import authoring as A
from pager.core import skills
from pager.lessons.mcp_server import TOOLS

SKILL = skills.builtin_dir() / "pager-hilfe"


def _text(*names: str) -> str:
    files = [SKILL / "SKILL.md"] if not names else [SKILL / "references" / n for n in names]
    return "\n".join(f.read_text(encoding="utf-8") for f in files)


def _all() -> str:
    return "\n".join(p.read_text(encoding="utf-8") for p in sorted(SKILL.rglob("*.md")))


def test_skill_is_shipped_and_valid():
    found = {s.name: s for s in skills.builtin()}
    assert "pager-hilfe" in found
    assert "JEDER Frage zu PAGER" in found["pager-hilfe"].description
    refs = {p.name for p in (SKILL / "references").glob("*.md")}
    for name in refs:
        assert f"references/{name}" in _text(), f"{name} fehlt in der Übersicht von SKILL.md"


def test_version_is_current():
    assert f"Stand: PAGER {__version__}" in _text(), "Version im Hilfe-Skill aktualisieren (SKILL.md)"


def test_all_settings_documented():
    doc = _text("einstellungen.md")
    missing = [f.name for f in fields(Settings) if f"`{f.name}`" not in doc]
    assert not missing, f"Einstellungen fehlen in references/einstellungen.md: {missing}"


def test_sidebar_documented():
    import pager.ui.main_window as main_window

    source = Path(main_window.__file__).read_text(encoding="utf-8")
    labels = re.findall(r'nav\("\w+", "([^"]+)"', source)
    assert labels, "Seitenleiste nicht gefunden"
    overview = _text()
    missing = [lbl for lbl in labels if f"**{lbl}**" not in overview]
    assert not missing, f"Einträge der Seitenleiste fehlen in SKILL.md: {missing}"


def test_modes_types_policies_tools_documented():
    doc = _all()
    missing = [k for k in BACKENDS if f"`{k}`" not in doc]
    missing += [k for k in A.QUESTION_TYPES if f"`{k}`" not in doc]
    missing += [k for k in PERMISSION_POLICIES if f"`{k}`" not in doc]
    missing += [k for k, _, _ in A.AGENT_DISPLAY if f"`{k}`" not in doc]
    missing += [t["name"] for t in TOOLS if f"`{t['name']}`" not in doc]
    missing += [k for k in A.WORKFLOW_KEYS if f"`{k}`" not in doc]
    assert not missing, f"Im Hilfe-Skill nicht dokumentiert: {missing}"


def test_skill_goes_to_every_agent_workspace(tmp_path):
    names = [s.folder for s in skills.for_agent()]
    assert names[0] == "pager-hilfe"
    skills.install(skills.for_agent(), tmp_path)
    target = tmp_path / ".claude" / "skills" / "pager-hilfe"
    assert (target / "SKILL.md").is_file() and (target / "references" / "technik.md").is_file()
