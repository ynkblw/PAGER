"""Große PDFs (mehr als 100 Seiten) vor dem Hauptlauf in Markdown-Teile zerlegen.

Lädt der Nutzer im Workflow eine sehr lange PDF hoch, zerlegt ein *Hilfs-Agent* in einer eigenen
Sitzung (eigener Kontext) die PDF vollständig und ohne Auslassungen in kleinere Markdown-Dateien.
Der Hauptlauf bekommt danach die Prompt-Vorlage und die Liste dieser Teile statt der PDF.

PAGER legt die Seitenbereiche und Dateinamen fest (je Teil :data:`PAGES_PER_PART` Seiten) und gibt
dem Hilfs-Agenten den maschinell extrahierten Rohtext als Hilfe mit. Fehlt am Ende ein Teil (z. B.
Agent abgebrochen, Demo-Modus, Copilot CLI ohne ACP), schreibt PAGER ihn aus dem Rohtext, damit
keine Seite verloren geht.

Ablage im Arbeitsordner::

    eingaben/<frage>/handbuch.pdf
    eingaben/<frage>/handbuch_teile/teil_01_seiten_001-020.md   ← Ergebnis des Hilfs-Agenten
    hilfsdateien/pdf-rohtext/handbuch/teil_01.txt                 ← Rohtext (Hilfe)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pager.core.prompting import HELPER_DIR, file_targets
from pager.core.workflow import Workflow

LARGE_PDF_PAGES = 100  # ab mehr als so vielen Seiten wird zerlegt
PAGES_PER_PART = 20
TASK_MARKER = "PAGER-PDF-ZERLEGUNG"  # steht im Auftrag an den Hilfs-Agenten (erkennt auch der Demo-Agent)
RAW_DIR = f"{HELPER_DIR}/pdf-rohtext"
MIN_PART_CHARS = 20  # kürzere Teil-Dateien gelten als nicht geschrieben


@dataclass
class Part:
    first: int  # erste Seite (1-basiert)
    last: int
    rel: str  # Markdown-Datei im Arbeitsordner
    raw: str  # Rohtext im Arbeitsordner

    @property
    def pages(self) -> str:
        return f"{self.first}–{self.last}"


@dataclass
class SplitJob:
    rel: str  # PDF im Arbeitsordner
    name: str
    pages: int
    folder: str  # Ordner der Markdown-Teile
    parts: list[Part] = field(default_factory=list)


def page_count(path: Path) -> int:
    """Seitenzahl einer PDF, 0 bei Fehlern (defekte Datei soll den Lauf nicht stoppen)."""
    try:
        from pypdf import PdfReader

        return len(PdfReader(path).pages)
    except Exception:  # noqa: BLE001
        return 0


def make_job(rel: str, pages: int, per_part: int = PAGES_PER_PART) -> SplitJob:
    src = Path(rel)
    folder = f"{src.parent.as_posix()}/{src.stem}_teile"
    width = max(3, len(str(pages)))
    job = SplitJob(rel, src.name, pages, folder)
    for i, first in enumerate(range(1, pages + 1, per_part), 1):
        last = min(pages, first + per_part - 1)
        job.parts.append(Part(first, last, f"{folder}/teil_{i:02d}_seiten_{first:0{width}d}-{last:0{width}d}.md",
                              f"{RAW_DIR}/{src.stem}/teil_{i:02d}.txt"))
    return job


def plan(root: Path, workflow: Workflow, answers: dict[str, Any]) -> list[SplitJob]:
    """Alle hochgeladenen PDFs mit mehr als :data:`LARGE_PDF_PAGES` Seiten (nur Uploads im Dialog,
    nicht die festen Dateien des Workflows)."""
    jobs = []
    for targets in file_targets(workflow, workflow.visible_answers(answers), fixed=False).values():
        for src, rel in targets:
            if Path(rel).suffix.lower() != ".pdf":
                continue
            path = root / rel if (root / rel).is_file() else Path(src)
            pages = page_count(path)
            if pages > LARGE_PDF_PAGES:
                jobs.append(make_job(rel, pages))
    return jobs


def write_raw_text(job: SplitJob, root: Path) -> int:
    """Extrahiert den Rohtext je Teil (Hilfe für den Agenten und Rückfall). Liefert Seiten mit Text."""
    from pypdf import PdfReader

    reader = PdfReader(root / job.rel)
    with_text = 0
    for part in job.parts:
        chunks = []
        for page in range(part.first, part.last + 1):
            try:
                text = (reader.pages[page - 1].extract_text() or "").strip()
            except Exception:  # noqa: BLE001 – einzelne defekte Seite überspringen
                text = ""
            with_text += bool(text)
            chunks.append(f"<!-- Seite {page} -->\n{text or '_(kein Text erkennbar – evtl. gescannt)_'}\n")
        target = root / part.raw
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("\n".join(chunks), encoding="utf-8")
    return with_text


def task_prompt(job: SplitJob) -> str:
    """Auftrag an den Hilfs-Agenten (eigene Sitzung, eigener Kontext)."""
    files = "\n".join(f"   - `{p.rel}` → Seiten {p.pages} (Rohtext: `{p.raw}`)" for p in job.parts)
    return f"""\
# Aufgabe: PDF vollständig in Markdown-Teile zerlegen ({TASK_MARKER})

Du bist ein Hilfs-Agent von PAGER. Die PDF `{job.rel}` hat {job.pages} Seiten und ist zu groß, um sie in
einem Stück zu verarbeiten. Zerlege sie vollständig in Markdown-Dateien. Ein anderer Agent arbeitet danach
nur mit diesen Dateien – was hier fehlt, ist für ihn verloren.

## Regeln (verbindlich)
1. Nichts auslassen, nichts zusammenfassen, nichts umformulieren. Übernimm den gesamten Inhalt jeder Seite:
   Fließtext, Überschriften, Aufzählungen, Tabellen (als Markdown-Tabellen), Zahlen, Einheiten, Formeln,
   Fußnoten, Bildunterschriften und inhaltliche Kopf-/Fußzeilen.
2. Abbildungen und Diagramme beschreibst du in einer Zeile `> Abbildung: …` mit allen erkennbaren
   Beschriftungen und Werten.
3. Markiere jeden Seitenbeginn mit `<!-- Seite N -->`.
4. Jede Datei beginnt mit der Überschrift `# {job.name} – Seiten A–B`.
5. Schreibe genau diese Dateien (Pfade relativ zum Arbeitsordner) mit genau diesen Seiten:
{files}
6. Der Rohtext ist maschinell aus der PDF extrahiert und kann Fehler haben (Spalten, Tabellen,
   Silbentrennung). Prüfe im Zweifel die PDF selbst. Seiten ohne Rohtext (z. B. gescannt) liest du direkt
   aus der PDF.
7. Arbeite die Teile nacheinander ab und lies jeweils nur die Seiten des aktuellen Teils.
8. Stelle keine Rückfragen. Antworte zum Schluss nur mit „fertig“ und der Anzahl der geschriebenen Dateien.
"""


def missing_parts(job: SplitJob, root: Path) -> list[Part]:
    missing = []
    for part in job.parts:
        path = root / part.rel
        try:
            ok = path.is_file() and len(path.read_text(encoding="utf-8", errors="replace").strip()) >= MIN_PART_CHARS
        except OSError:
            ok = False
        if not ok:
            missing.append(part)
    return missing


def fill_missing(job: SplitJob, root: Path) -> list[Part]:
    """Schreibt fehlende Teile aus dem Rohtext (damit keine Seite fehlt). Liefert die ergänzten Teile."""
    missing = missing_parts(job, root)
    for part in missing:
        raw_path = root / part.raw
        if not raw_path.is_file():
            write_raw_text(job, root)
        raw = raw_path.read_text(encoding="utf-8") if raw_path.is_file() else ""
        target = root / part.rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(f"# {job.name} – Seiten {part.pages}\n\n"
                          "_(Maschinell extrahierter Text – Tabellen und Layout können abweichen.)_\n\n"
                          f"{raw}", encoding="utf-8")
    return missing


def split_map(jobs: list[SplitJob]) -> dict[str, tuple[int, list[tuple[str, str]]]]:
    """Für ``prepare_prompt(split=…)``: ``{pdf: (seiten, [(teil, seiten)])}``."""
    return {job.rel: (job.pages, [(p.rel, p.pages) for p in job.parts]) for job in jobs}
