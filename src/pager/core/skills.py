"""Skills für den KI-Agenten: aus einem Ordner einlesen und in den Arbeitsordner eines Laufs legen.

Ein Skill ist ein Ordner mit einer ``SKILL.md`` (Agent-Skills-Format: YAML-Kopf mit ``name`` und
``description``, darunter die Anleitung, optional weitere Dateien und Skripte). PAGER durchsucht den
in den Einstellungen gewählten Ordner samt Unterordnern nach solchen Skills.

Vor jedem Agent-Lauf kopiert PAGER die Skills nach ``<Arbeitsordner>/.claude/skills/<skill>/``.
Dort finden sie Claude Code und die GitHub Copilot CLI als Projekt-Skills, ohne dass der Agent
besonders gestartet werden muss.
"""

from __future__ import annotations

import os
import shutil
from dataclasses import dataclass
from pathlib import Path

import yaml

SKILL_FILE = "SKILL.md"
INSTALL_DIR = Path(".claude") / "skills"
_SKIP_DIRS = {"node_modules", "__pycache__"}
_COPY_IGNORE = shutil.ignore_patterns(".git", "__pycache__", "node_modules", ".DS_Store")


@dataclass(frozen=True)
class Skill:
    name: str  # Name aus der SKILL.md (sonst Ordnername)
    description: str
    path: Path  # Ordner des Skills

    @property
    def folder(self) -> str:
        return self.path.name


def read_skill(folder: Path) -> Skill:
    """Liest Name und Beschreibung aus dem YAML-Kopf der ``SKILL.md``."""
    meta: dict = {}
    try:
        text = (folder / SKILL_FILE).read_text(encoding="utf-8-sig")
    except OSError:
        text = ""
    if text.startswith("---"):
        head = text[3:].split("\n---", 1)[0]
        try:
            loaded = yaml.safe_load(head)
            meta = loaded if isinstance(loaded, dict) else {}
        except yaml.YAMLError:
            meta = {}
    name = str(meta.get("name") or folder.name).strip()
    description = " ".join(str(meta.get("description") or "").split())
    return Skill(name, description, folder)


def discover(root: Path | str | None) -> tuple[list[Skill], list[str]]:
    """Alle Skills unterhalb von ``root`` (rekursiv) und Hinweise (z. B. doppelte Namen)."""
    if not root or not str(root).strip():
        return [], []
    root = Path(root)
    if not root.is_dir():
        return [], [f"Skill-Ordner nicht gefunden: {root}"]
    skills: list[Skill] = []
    notes: list[str] = []
    seen: dict[str, Path] = {}
    for current, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and d not in _SKIP_DIRS)
        if not any(f.lower() == SKILL_FILE.lower() for f in files):
            continue
        folder = Path(current)
        dirs[:] = []  # Unterordner eines Skills gehören zum Skill (z. B. scripts/, references/)
        key = folder.name.lower()
        if key in seen:
            notes.append(f"Skill „{folder.name}“ doppelt – verwendet wird {seen[key]}, nicht {folder}.")
            continue
        seen[key] = folder
        skills.append(read_skill(folder))
    skills.sort(key=lambda s: s.name.lower())
    return skills, notes


def install(skills: list[Skill], workspace: Path) -> list[str]:
    """Kopiert die Skills in den Arbeitsordner. Liefert Hinweise zu Fehlern (Lauf läuft weiter)."""
    problems = []
    target_root = workspace / INSTALL_DIR
    for skill in skills:
        try:
            shutil.copytree(skill.path, target_root / skill.folder, dirs_exist_ok=True, ignore=_COPY_IGNORE)
        except (OSError, shutil.Error) as exc:
            problems.append(f"Skill „{skill.name}“ konnte nicht bereitgestellt werden: {exc}")
    return problems


# ---------------------------------------------------------------------------
# Beim Start eingelesene Skills (Einstellungen → Skills)

_found: list[Skill] = []
_notes: list[str] = []


def refresh(root: Path | str | None) -> list[Skill]:
    global _found, _notes
    _found, _notes = discover(root)
    return _found


def current() -> list[Skill]:
    return list(_found)


def notes() -> list[str]:
    return list(_notes)
