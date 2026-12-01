"""Skills für den KI-Agenten: aus einem Ordner einlesen und in den Arbeitsordner eines Laufs legen.

Ein Skill ist im Agent-Skills-Format eine Markdown-Datei mit YAML-Kopf (``name``, ``description``),
darunter die Anleitung. PAGER durchsucht den in den Einstellungen gewählten Ordner samt Unterordnern
und erkennt:

* **Skill-Ordner** – ein Ordner mit einer ``SKILL.md`` (Groß-/Kleinschreibung egal). Liegt dort keine
  ``SKILL.md``, genügt auch eine andere ``.md`` mit YAML-Kopf (z. B. ``mein-skill/mein-skill.md``).
  Alles im Ordner (Unterordner wie ``scripts/``, ``references/``, Index-Dateien …) gehört zum Skill.
* **Einzelne Skill-Dateien** – eine ``.md`` mit YAML-Kopf, die lose im gewählten Ordner liegt (oder
  neben weiteren Skill-Dateien in einem Ordner ohne ``SKILL.md``).

Vor jedem Agent-Lauf kopiert PAGER die Skills nach ``<Arbeitsordner>/.claude/skills/<skill>/SKILL.md``
(samt der übrigen Dateien eines Skill-Ordners). Dort finden sie Claude Code und die GitHub Copilot CLI
als Projekt-Skills, ohne dass der Agent besonders gestartet werden muss.
"""

from __future__ import annotations

import os
import re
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
    name: str  # Name aus dem YAML-Kopf (sonst Ordner- bzw. Dateiname)
    description: str
    path: Path  # Ordner des Skills (bei einer einzelnen Datei: die Datei)
    main: Path  # die Markdown-Datei mit der Anleitung (wird zur SKILL.md)

    @property
    def single_file(self) -> bool:
        return self.path == self.main

    @property
    def folder(self) -> str:
        """Ordnername unter ``.claude/skills/``."""
        if not self.single_file:
            return self.path.name
        return _slug(self.name) or _slug(self.main.stem) or "skill"


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def _front_matter(file: Path) -> dict | None:
    """YAML-Kopf einer Markdown-Datei, ``None`` wenn keiner vorhanden ist."""
    try:
        text = file.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError):
        return None
    text = text.replace("\r\n", "\n")
    if not text.startswith("---\n"):
        return None
    head = text[4:].split("\n---", 1)[0]
    try:
        loaded = yaml.safe_load(head)
    except yaml.YAMLError:
        return None
    return loaded if isinstance(loaded, dict) else None


def _make(main: Path, path: Path, meta: dict | None) -> Skill:
    meta = meta or {}
    fallback = main.stem if path == main else path.name
    name = str(meta.get("name") or fallback).strip()
    description = " ".join(str(meta.get("description") or "").split())
    return Skill(name, description, path, main)


def read_skill(folder: Path) -> Skill:
    """Liest Name und Beschreibung aus dem YAML-Kopf der ``SKILL.md`` eines Skill-Ordners."""
    main = folder / SKILL_FILE
    return _make(main, folder, _front_matter(main))


def _is_skill_meta(meta: dict | None) -> bool:
    return bool(meta) and bool(meta.get("name") or meta.get("description"))


def discover(root: Path | str | None) -> tuple[list[Skill], list[str]]:
    """Alle Skills unterhalb von ``root`` (rekursiv) und Hinweise (z. B. doppelte Namen)."""
    if not root or not str(root).strip():
        return [], []
    root = Path(str(root).strip()).expanduser()
    if not root.is_dir():
        return [], [f"Skill-Ordner nicht gefunden: {root}"]
    skills: list[Skill] = []
    notes: list[str] = []
    seen: dict[str, Path] = {}

    def add(skill: Skill):
        key = skill.folder.lower()
        if key in seen:
            notes.append(f"Skill „{skill.folder}“ doppelt – verwendet wird {seen[key]}, nicht {skill.path}.")
            return
        seen[key] = skill.path
        skills.append(skill)

    for current, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and d not in _SKIP_DIRS)
        folder = Path(current)
        md_files = sorted(f for f in files if f.lower().endswith(".md") and not f.startswith("."))
        skill_md = next((f for f in md_files if f.lower() == SKILL_FILE.lower()), None)
        if skill_md:
            main = folder / skill_md
            add(_make(main, folder, _front_matter(main)))
            dirs[:] = []  # Unterordner eines Skills gehören zum Skill (z. B. scripts/, references/)
            continue
        candidates = [(folder / f, meta) for f in md_files if _is_skill_meta(meta := _front_matter(folder / f))]
        if not candidates:
            continue
        if folder != root:
            # Ordner ohne SKILL.md: eine Skill-Datei (oder die gleichnamige) macht ihn zum Skill-Ordner
            named = [c for c in candidates if c[0].stem.lower() == folder.name.lower()]
            if len(candidates) == 1 or len(named) == 1:
                main, meta = named[0] if named else candidates[0]
                add(_make(main, folder, meta))
                dirs[:] = []
                continue
        for main, meta in candidates:  # lose Skill-Dateien
            add(_make(main, main, meta))
    skills.sort(key=lambda s: s.name.lower())
    return skills, notes


def install(skills: list[Skill], workspace: Path) -> list[str]:
    """Kopiert die Skills in den Arbeitsordner. Liefert Hinweise zu Fehlern (Lauf läuft weiter)."""
    problems = []
    target_root = workspace / INSTALL_DIR
    for skill in skills:
        target = target_root / skill.folder
        try:
            if skill.single_file:
                target.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(skill.main, target / SKILL_FILE)
                continue
            shutil.copytree(skill.path, target, dirs_exist_ok=True, ignore=_COPY_IGNORE)
            copied = target / skill.main.relative_to(skill.path)
            if copied.name != SKILL_FILE:
                os.replace(copied, target / SKILL_FILE)
        except (OSError, shutil.Error) as exc:
            problems.append(f"Skill „{skill.name}“ konnte nicht bereitgestellt werden: {exc}")
    return problems


# ---------------------------------------------------------------------------
# Mitgelieferte Skills (immer dabei, z. B. „pager-hilfe“)


def builtin_dir() -> Path:
    return Path(__file__).resolve().parent.parent / "resources" / "skills"


def builtin() -> list[Skill]:
    """Skills, die PAGER selbst mitbringt (``resources/skills``)."""
    return discover(builtin_dir())[0]


def for_agent() -> list[Skill]:
    """Alles, was ein Agent-Lauf bekommt: mitgelieferte Skills und die aus dem Skill-Ordner.

    Bei gleichem Ordnernamen gilt der mitgelieferte Skill (z. B. bleibt „pager-hilfe“ immer aktuell)."""
    own = builtin()
    names = {s.folder.lower() for s in own}
    return own + [s for s in current() if s.folder.lower() not in names]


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
