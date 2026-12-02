"""Arbeitsordner pro Lauf: Eingaben, Auftrag, Ergebnis und Metadaten.

Jeder Lauf ist nachvollziehbar abgelegt (z. B. für Rückfragen oder Audits)::

    runs/2026-11-25_093000_mein-workflow/
        AUFTRAG.md            – vollständiger Prompt (inkl. eingebetteter Dateiinhalte)
        eingaben/<frage>/…    – kopierte Unterlagen
        ergebnis.md           – Antwort von Copilot
        meta.json             – Workflow, Antworten, Status
"""

from __future__ import annotations

import datetime as dt
import json
import re
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pager.core.prompting import HELPER_DIR, INPUT_DIR, LONG_PROMPT_CHARS, Attachment, file_targets
from pager.core.workflow import Workflow

PROMPT_FILE = "AUFTRAG.md"
META_FILE = "meta.json"
ANSWER_FILE = "AGENT_ANTWORT.md"  # Chat-Antwort bei Rückgabe „nur Dateien“ (nicht angezeigt)
TRANSCRIPT_PREFIX = "agent_"  # Verläufe der Agent-Fenster: agent_<schritt>.md
OUTPUT_DIR = "ergebnisse"  # hier legt der Agent seine Ergebnis-Dateien ab (steht im Prompt)

# Was der Agent zum Arbeiten braucht, den Nutzer aber nicht interessiert -------------------------
# nie anzeigen: Ordner für Umgebungen/Zwischenstände, Protokolle, Sicherungen, LaTeX-Hilfsdateien
_JUNK_DIRS = {HELPER_DIR, "venv", "env", "node_modules", "site-packages", "__pycache__", "tmp", "temp",
              "scratch", "cache"}
_JUNK_SUFFIXES = {".pyc", ".pyo", ".log", ".tmp", ".temp", ".bak", ".swp", ".swo", ".lock", ".pid",
                  ".aux", ".out", ".toc", ".fls", ".fdb_latexmk", ".synctex", ".nav", ".snm", ".bbl", ".blg"}
_JUNK_NAMES = {"thumbs.db", "desktop.ini", "requirements.txt", "package.json", "package-lock.json"}
# Skripte (z. B. make_pdf.py): nur zeigen, wenn der Agent sonst nichts angelegt hat
_SCRIPT_SUFFIXES = {".py", ".sh", ".bash", ".zsh", ".ps1", ".bat", ".cmd", ".js", ".mjs", ".cjs", ".ts",
                    ".rb", ".pl", ".r", ".ipynb"}
# Quelltext eines fertigen Dokuments (bericht.md → bericht.pdf): nur das fertige Dokument zeigen
_FINAL_SUFFIXES = {".pdf", ".docx", ".xlsx", ".pptx", ".odt", ".ods", ".odp"}
_SOURCE_SUFFIXES = {".md", ".html", ".htm", ".tex", ".txt", ".typ", ".rst", ".csv"}


def _is_junk(rel: Path) -> bool:
    name = rel.name.lower()
    return (any(p.lower() in _JUNK_DIRS for p in rel.parts[:-1])
            or rel.suffix.lower() in _JUNK_SUFFIXES or name in _JUNK_NAMES
            or name.startswith("~") or name.endswith("~") or name.endswith(".synctex.gz"))


def relevant_files(files: list[Path], root: Path) -> list[Path]:
    """Nur die für den Nutzer relevanten Dateien: ohne Hilfsdateien, Skripte und Quelltexte."""
    files = [f for f in files if not _is_junk(f.relative_to(root))]
    final = {f.with_suffix("") for f in files if f.suffix.lower() in _FINAL_SUFFIXES}
    files = [f for f in files if not (f.suffix.lower() in _SOURCE_SUFFIXES and f.with_suffix("") in final)]
    documents = [f for f in files if f.suffix.lower() not in _SCRIPT_SUFFIXES]
    return documents or files


# Namensregel für Ergebnis-Dateien, die PAGER zurückgibt: <Workflow>_<Datum>_ATLai.<endung>
RESULT_SUFFIX = "ATLai"


def workflow_slug(name: str) -> str:
    """Workflow-Name als Teil eines Dateinamens (ohne Sonderzeichen, Leerzeichen → „-“)."""
    text = re.sub(r'[<>:"/\\|?*\x00-\x1f()\[\]{}]', "", name or "")
    text = re.sub(r"[\s_]+", "-", text.strip())
    text = re.sub(r"-{2,}", "-", text).strip("-.")
    return text[:60].rstrip("-.") or "Workflow"


def result_name(workflow_name: str, day: dt.date, suffix: str, n: int = 1) -> str:
    """``Lieferantenbewertung_2026-12-01_ATLai.pdf`` – ab der zweiten Datei gleicher Endung mit ``_2``."""
    base = f"{workflow_slug(workflow_name)}_{day.isoformat()}_{RESULT_SUFFIX}"
    return f"{base}{'' if n <= 1 else f'_{n}'}{suffix.lower()}"


def _json_default(value: Any) -> Any:
    if isinstance(value, (dt.date, dt.datetime)):
        return value.isoformat()
    if isinstance(value, Path):
        return str(value)
    raise TypeError(type(value))


@dataclass
class RunWorkspace:
    root: Path

    @classmethod
    def create(cls, runs_dir: Path, workflow: Workflow) -> "RunWorkspace":
        stamp = dt.datetime.now().strftime("%Y-%m-%d_%H%M%S")
        root = runs_dir / f"{stamp}_{workflow.id}"
        n = 2
        while root.exists():
            root = runs_dir / f"{stamp}_{workflow.id}_{n}"
            n += 1
        root.mkdir(parents=True)
        return cls(root)

    def prepare(self, workflow: Workflow, answers: dict[str, Any], prompt: str,
                attachments: list[Attachment]) -> list[str]:
        """Kopiert die Unterlagen (Nachvollziehbarkeit), schreibt den Prompt, liefert Hinweise."""
        self.copy_inputs(workflow, answers)
        (self.root / PROMPT_FILE).write_text(prompt, encoding="utf-8")
        return attachment_warnings(attachments, len(prompt))

    def copy_inputs(self, workflow: Workflow, answers: dict[str, Any]) -> None:
        """Kopiert hochgeladene Dateien nach ``eingaben/`` (auch für Agent-Fenster: Agent liest dort)."""
        for targets in file_targets(workflow, workflow.visible_answers(answers)).values():
            for src, rel in targets:
                dest = self.root / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                if not dest.exists() or dest.stat().st_mtime < Path(src).stat().st_mtime:
                    shutil.copy2(src, dest)

    def write_transcript(self, step_id: str, text: str) -> Path:
        """Gesprächsverlauf eines Agent-Fensters (``agent_<schritt>.md``)."""
        path = self.root / f"{TRANSCRIPT_PREFIX}{step_id}.md"
        path.write_text(text, encoding="utf-8")
        return path

    @property
    def output_dir(self) -> Path:
        return self.root / OUTPUT_DIR

    def result_files(self) -> list[Path]:
        """Ergebnis-Dateien für die Anzeige: der Ergebnisordner, sonst alles, was der Agent anlegte –
        jeweils nur, was für den Nutzer relevant ist (siehe :func:`relevant_files`)."""
        files = self.agent_files()
        in_output = relevant_files([f for f in files if f.relative_to(self.root).parts[0] == OUTPUT_DIR],
                                   self.root)
        return in_output or relevant_files(files, self.root)

    def import_files(self, paths: list[str]) -> list[Path]:
        """Kopiert Dateien, die der Agent außerhalb des Arbeitsordners geschrieben hat, in den
        Ergebnisordner (z. B. ein PDF unter /tmp). Dateien im Arbeitsordner bleiben, wo sie sind."""
        copied = []
        root = self.root.resolve()
        for raw in paths:
            src = Path(raw)
            try:
                if not src.is_absolute() or not src.is_file() or src.resolve().is_relative_to(root):
                    continue
                self.output_dir.mkdir(exist_ok=True)
                dest = self.output_dir / src.name
                n = 2
                while dest.exists() and not dest.samefile(src):
                    dest = self.output_dir / f"{src.stem}_{n}{src.suffix}"
                    n += 1
                shutil.copy2(src, dest)
                copied.append(dest)
            except OSError:
                continue
        return copied

    def agent_files(self) -> list[Path]:
        """Dateien, die der Agent im Arbeitsordner angelegt hat (ohne PAGERs eigene Dateien).

        Nicht dazu zählen: Auftrag, Metadaten, Chat-Antwort, Verläufe der Agent-Fenster, die
        hochgeladenen Unterlagen (``eingaben/``) sowie versteckte Ordner wie ``.claude/`` (Skills).
        """
        if not self.root.is_dir():
            return []
        own = {PROMPT_FILE, META_FILE, ANSWER_FILE, self.read_meta().get("result_file")}
        result = []
        for path in sorted(self.root.rglob("*")):
            rel = path.relative_to(self.root)
            if not path.is_file() or any(p.startswith(".") or p == "__pycache__" for p in rel.parts):
                continue
            if rel.parts[0] == INPUT_DIR:
                continue
            if len(rel.parts) == 1 and (rel.name in own or (
                    rel.name.startswith(TRANSCRIPT_PREFIX) and rel.suffix == ".md")):
                continue
            result.append(path)
        return result

    # ---- Metadaten ---------------------------------------------------
    def write_meta(self, **values: Any) -> None:
        meta = self.read_meta()
        meta.update(values)
        (self.root / META_FILE).write_text(
            json.dumps(meta, indent=2, ensure_ascii=False, default=_json_default), encoding="utf-8"
        )

    def read_meta(self) -> dict[str, Any]:
        path = self.root / META_FILE
        if not path.exists():
            return {}
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}

    def write_result(self, text: str, filename: str) -> Path:
        path = self.root / filename
        path.write_text(text, encoding="utf-8")
        return path

    def apply_result_names(self, workflow_name: str, day: dt.date | None = None) -> list[Path]:
        """Benennt die Ergebnis-Dateien nach der Regel ``<Workflow>_<Datum>_ATLai.<endung>`` um.

        Dateien, die schon so heißen, bleiben unverändert. Liefert die Ergebnis-Dateien danach."""
        day = day or self.run_date()
        files = self.result_files()
        pattern = re.compile(re.escape(result_name(workflow_name, day, "")) + r"(_\d+)?\.[^.]+$", re.I)
        taken = {f.name.lower() for f in files if pattern.fullmatch(f.name)}
        for f in files:
            if pattern.fullmatch(f.name):
                continue
            n = 1
            while (name := result_name(workflow_name, day, f.suffix, n)).lower() in taken \
                    or (f.parent / name).exists():
                n += 1
            try:
                f.rename(f.parent / name)
            except OSError:
                continue
            taken.add(name.lower())
        return self.result_files()

    def run_date(self) -> dt.date:
        """Datum des Laufs (aus meta.json, sonst heute)."""
        try:
            return dt.datetime.fromisoformat(self.read_meta().get("created") or "").date()
        except (TypeError, ValueError):
            return dt.date.today()

    def read_result(self) -> str:
        name = self.read_meta().get("result_file")
        if name and (self.root / name).exists():
            return (self.root / name).read_text(encoding="utf-8")
        return ""


def attachment_warnings(attachments: list[Attachment], prompt_chars: int) -> list[str]:
    warnings = []
    for a in attachments:
        if a.split:
            continue
        if a.error:
            warnings.append(f"{a.name}: Inhalt konnte nicht gelesen werden ({a.error}) – bitte im Chat anhängen.")
        elif not a.embedded:
            warnings.append(f"{a.name}: kein Textformat – bitte im Chat manuell anhängen.")
        elif a.truncated:
            warnings.append(f"{a.name}: sehr lang, nur der Anfang wurde eingebettet.")
    if prompt_chars > LONG_PROMPT_CHARS:
        warnings.append(f"Der Prompt ist sehr lang ({prompt_chars:,} Zeichen). Copilot Chat kürzt evtl. – "
                        "ggf. weniger oder kleinere Dateien verwenden.".replace(",", "."))
    return warnings


def list_runs(runs_dir: Path) -> list[tuple[RunWorkspace, dict[str, Any]]]:
    if not runs_dir.is_dir():
        return []
    runs = []
    for folder in sorted(runs_dir.iterdir(), reverse=True):
        if folder.is_dir() and (folder / META_FILE).exists():
            ws = RunWorkspace(folder)
            runs.append((ws, ws.read_meta()))
    return runs
