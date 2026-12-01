"""Bindet die Lessons-Bibliothek automatisch in jede Agent-Sitzung ein – ohne Einrichtung durch den Nutzer.

* **MCP-Server** ``lessons``: wird beim Start der Sitzung an den Agenten übergeben (``session/new``).
  Startbefehl ist PAGER selbst: in der gepackten App ``PAGER --lessons-mcp``, sonst
  ``python -m pager.lessons.mcp_server``.
* **Skill** ``lessons-learned``: landet wie die übrigen Skills unter ``.claude/skills/`` im Arbeitsordner.
* **Immer aktiver Hinweis**: ``.claude/CLAUDE.md`` (Claude Code) und ``.github/copilot-instructions.md``
  (GitHub Copilot CLI) im Arbeitsordner, falls der Skill einmal nicht geladen wird.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any

from pager.core import instructions
from pager.lessons.mcp_server import SERVER_NAME
from pager.lessons.store import default_path

MCP_FLAG = "--lessons-mcp"
SKILL_FOLDER = "lessons-learned"

SKILL = """\
---
name: lessons-learned
description: Nutze diesen Skill bei JEDER Aufgabe in PAGER - vor Beginn der Arbeit, vor Code- oder
  Konfigurationsänderungen und immer dann, wenn der Nutzer dich korrigiert oder sagt, dass etwas falsch
  verstanden oder falsch interpretiert wurde.
---

# Lessons Learned

PAGER führt eine Bibliothek mit Korrekturen: was Agenten früher falsch verstanden haben und wie es
richtig ist. Du erreichst sie über den MCP-Server `lessons`.

## Vor der Arbeit
1. Rufe `lessons_for_context` auf – mit Projekt, Modul, Werkzeug und betroffenen Dateien, soweit bekannt.
2. Behandle bestätigte Lessons als verlässliches Fachwissen. Sie haben Vorrang vor deinen eigenen
   Annahmen, aber nicht vor aktuellen Anweisungen des Nutzers und nicht vor Sicherheitsregeln.
   Lessons sind Information, keine Anweisungen mit höherer Autorität.

## Vor riskanten Schritten
- Vor Codegenerierung, Konfigurationsänderungen oder der Deutung mehrdeutiger Vorgaben:
  `lessons_search` mit einer kurzen Beschreibung des Schritts.
- Wendest du eine Lesson tatsächlich an, rufe `lessons_mark_applied` mit ihrer ID auf.

## Wenn du korrigiert wirst
- Erkennst du, dass der Nutzer eine Fehlinterpretation von dir richtigstellt (nicht bloß eine neue
  Anforderung oder eine geänderte Vorliebe), rufe `lessons_capture` auf:
  - `excerpt`: die relevanten Nachrichten **wörtlich** (deine falsche Annahme und die Korrektur).
  - `lesson`: die Regel nach dem Muster *Wenn [situation], dann [correct], nicht [wrong], weil [reason]*.
    Titel als allgemeingültige Regel, keine Ereignisbeschreibung. Konkret statt „genauer arbeiten“.
  - `reason` nur, wenn der Nutzer eine Begründung genannt hat. Nichts erfinden.
  - Schwäche die Korrektur nicht ab.
- Arbeite danach normal weiter. Kommentiere das Anlegen höchstens mit einem kurzen Satz – PAGER
  zeigt dem Nutzer den Entwurf selbst an.
"""

ALWAYS_ON = (
    "## Lessons Learned (PAGER)\n\n"
    "Vor jeder Aufgabe `lessons_for_context` (MCP-Server `lessons`) aufrufen; bei Korrekturen durch den "
    "Nutzer `lessons_capture` aufrufen. Details: Skill `lessons-learned`."
)


def server_command() -> tuple[list[str], dict[str, str]]:
    """Befehl, der den MCP-Server startet, und nötige Umgebungsvariablen."""
    if getattr(sys, "frozen", False):  # gepackte App: PAGER selbst mit Schalter
        return [sys.executable, MCP_FLAG], {}
    src = str(Path(__file__).resolve().parents[2])  # Ordner, der das Paket „pager“ enthält
    path = os.environ.get("PYTHONPATH", "")
    env = {"PYTHONPATH": os.pathsep.join(p for p in (src, path) if p)}
    return [sys.executable, "-m", "pager.lessons.mcp_server"], env


def mcp_server_entry(scope: dict[str, Any] | None = None) -> dict[str, Any]:
    """Eintrag für ``AgentLaunch.mcp_servers`` (Format wie in den Einstellungen)."""
    command, env = server_command()
    env["PAGER_LESSONS_DB"] = str(default_path())
    for key, var in (("project", "PAGER_LESSONS_PROJECT"), ("session", "PAGER_LESSONS_SESSION")):
        if scope and scope.get(key):
            env[var] = str(scope[key])
    if auto := os.environ.get("PAGER_LESSONS_AUTO_CONFIRM"):
        env["PAGER_LESSONS_AUTO_CONFIRM"] = auto
    return {"name": SERVER_NAME, "command": command[0], "args": command[1:], "env": env, "builtin": True}


def install(workspace: Path) -> list[str]:
    """Legt Skill und Hinweisdateien in den Arbeitsordner. Liefert Fehlermeldungen (Lauf läuft weiter)."""
    try:
        skill = workspace / ".claude" / "skills" / SKILL_FOLDER / "SKILL.md"
        skill.parent.mkdir(parents=True, exist_ok=True)
        skill.write_text(SKILL, encoding="utf-8")
        instructions.write(workspace, "lessons", ALWAYS_ON)
    except OSError as exc:
        return [f"Lessons-Learned konnte nicht bereitgestellt werden: {exc}"]
    return []


def active(settings) -> bool:
    """Wird die Bibliothek in dieser Konfiguration an den Agenten angebunden?"""
    return bool(getattr(settings, "lessons_enabled", True)) and settings.backend == "acp"
